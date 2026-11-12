"""Local accounts and cookie sessions (stdlib only).

Users live in ``data/users.json`` (scrypt-hashed passwords). A session is a signed, expiring cookie;
the signing secret is generated once in ``data/auth_secret``. No roles: every signed-in user has full access.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from cell.errors import api_error

COOKIE = "vigie_session"
SESSION_SECONDS = 12 * 3600
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._@+-]{2,63}$")
MIN_PASSWORD = 8
LOCK_AFTER = 5  # failed logins per (ip, user) ...
LOCK_WINDOW_S = 300  # ... within this window
SIGNUPS_PER_HOUR = 10  # per ip

_lock = threading.Lock()
_failures: dict[str, list[float]] = {}
_signups: dict[str, list[float]] = {}


def _data_dir() -> Path:
    from cell.api.dependencies import app_state  # deferred: cell.api imports this module

    return app_state.store.root


# ---------------------------------------------------------------- storage

def _users_path() -> Path:
    return _data_dir() / "users.json"


def _load_users() -> dict[str, dict[str, str]]:
    p = _users_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _save_users(users: dict[str, dict[str, str]]) -> None:
    p = _users_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # owner-only: holds password hashes
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2)
    os.replace(tmp, p)  # atomic


# Accounts live in PostgreSQL when $DATABASE_URL is set (containers), else in data/users.json (local dev, tests).
# ponytail: one short connection per call, no pool; fine for a single-team tool, add psycopg_pool if it ever matters.
_USERS_DDL = "CREATE TABLE IF NOT EXISTS users (username text PRIMARY KEY, hash text NOT NULL, created_at text NOT NULL)"


def _db_connect():  # noqa: ANN202 - psycopg is an optional dependency, imported only when a database is configured
    import psycopg

    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute(_USERS_DDL)
    return conn


def user_get(username: str) -> dict[str, str] | None:
    if "DATABASE_URL" in os.environ:
        with _db_connect() as conn:
            row = conn.execute("SELECT hash, created_at FROM users WHERE username = %s", (username,)).fetchone()
        return {"hash": row[0], "created_at": row[1]} if row else None
    return _load_users().get(username)


def user_add(username: str, password_hash: str, created_at: str) -> bool:
    """False when the username is taken."""
    if "DATABASE_URL" in os.environ:
        with _db_connect() as conn:
            cur = conn.execute("INSERT INTO users VALUES (%s, %s, %s) ON CONFLICT DO NOTHING", (username, password_hash, created_at))
        return cur.rowcount == 1
    users = _load_users()
    if username in users:
        return False
    users[username] = {"hash": password_hash, "created_at": created_at}
    _save_users(users)
    return True


def _secret() -> bytes:
    p = _data_dir() / "auth_secret"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        try:  # O_EXCL: never overwrite a secret another process just created; owner-only permissions
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    return p.read_text(encoding="utf-8").strip().encode()


# ---------------------------------------------------------------- passwords and tokens

def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        candidate = hash_password(password, bytes.fromhex(salt)).split("$")[2]
    except ValueError:
        return False
    return hmac.compare_digest(candidate, digest)


def make_token(username: str, now: float | None = None) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"u": username, "exp": int((now or time.time()) + SESSION_SECONDS)}).encode()).decode()
    sig = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_token(token: str, now: float | None = None) -> str | None:
    """Username of a valid, unexpired token, else None."""
    try:
        body, sig = token.rsplit(".", 1)
        good = hmac.new(_secret(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(body.encode()))
        return str(data["u"]) if data["exp"] > (now or time.time()) else None
    except (ValueError, KeyError):
        return None


# ---------------------------------------------------------------- dependency

def require_user(request: Request) -> str:
    """Signed-in username, or 401. Unsafe requests must come from this site (CSRF guard)."""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        if origin and origin.split("://", 1)[-1] != request.headers.get("host"):
            raise api_error(403, "bad_origin", "Origine de la requête refusée")
    user = read_token(request.cookies.get(COOKIE, ""))
    if user is None or user_get(user) is None:
        raise api_error(401, "unauthenticated", "Connexion requise")
    return user


# ---------------------------------------------------------------- routes

router = APIRouter(prefix="/auth", tags=["auth"])


class Credentials(BaseModel):
    username: str
    password: str


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


def _recent(table: dict[str, list[float]], key: str, window: float) -> list[float]:
    now = time.time()
    table[key] = [t for t in table.get(key, []) if now - t < window]
    return table[key]


def _set_cookie(response: Response, username: str) -> None:
    response.set_cookie(COOKIE, make_token(username), max_age=SESSION_SECONDS, httponly=True, samesite="lax", path="/")


@router.post("/register")
def register(body: Credentials, request: Request, response: Response) -> dict[str, str]:
    username = body.username.strip().lower()
    if not USERNAME_RE.match(username):
        raise api_error(422, "bad_username", "Identifiant : 3 à 64 caractères, sans espace ni accent (lettres, chiffres, . _ - @ +)")
    if len(body.password) < MIN_PASSWORD:
        raise api_error(422, "weak_password", f"Mot de passe : {MIN_PASSWORD} caractères minimum")
    with _lock:
        if len(_recent(_signups, _ip(request), 3600)) >= SIGNUPS_PER_HOUR:
            raise api_error(429, "too_many_signups", "Trop de créations de compte, réessayez plus tard")
        if not user_add(username, hash_password(body.password), time.strftime("%Y-%m-%dT%H:%M:%S%z")):
            raise api_error(409, "username_taken", "Cet identifiant existe déjà")
        _signups[_ip(request)].append(time.time())
    _set_cookie(response, username)
    return {"username": username}


@router.post("/login")
def login(body: Credentials, request: Request, response: Response) -> dict[str, str]:
    username = body.username.strip().lower()
    key = f"{_ip(request)}|{username}"
    with _lock:
        if len(_recent(_failures, key, LOCK_WINDOW_S)) >= LOCK_AFTER:
            raise api_error(429, "locked", "Trop de tentatives : réessayez dans quelques minutes")
        user = user_get(username)
        ok = verify_password(body.password, user["hash"]) if user else (hash_password(body.password) and False)
        if not ok:
            _failures[key].append(time.time())
            raise api_error(401, "bad_credentials", "Identifiant ou mot de passe incorrect")
        _failures.pop(key, None)
    _set_cookie(response, username)
    return {"username": username}


@router.post("/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: str = Depends(require_user)) -> dict[str, str]:
    return {"username": user}
