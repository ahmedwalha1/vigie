"""Local accounts and cookie sessions."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cell import auth
from cell.api.app import app
from cell.api.dependencies import app_state
from cell.store import IncidentStore


@pytest.fixture
def client(tmp_path: Path):
    app_state.store = IncidentStore(base_dir=tmp_path / "data" / "incidents")
    auth._failures.clear()
    auth._signups.clear()
    return TestClient(app)


def test_api_requires_login(client: TestClient):
    assert client.get("/incidents").status_code == 401
    assert client.get("/config").status_code == 401
    assert client.get("/auth/me").status_code == 401
    assert client.get("/health").status_code == 200  # public


def test_register_login_logout(client: TestClient):
    r = client.post("/auth/register", json={"username": "Alice", "password": "motdepasse1"})
    assert r.status_code == 200 and r.json() == {"username": "alice"}
    assert client.get("/auth/me").json() == {"username": "alice", "has_photo": False}  # register signs in
    assert client.get("/incidents").status_code == 200
    client.post("/auth/logout")
    assert client.get("/incidents").status_code == 401
    assert client.post("/auth/login", json={"username": "alice", "password": "wrong"}).status_code == 401
    assert client.post("/auth/login", json={"username": "ALICE", "password": "motdepasse1"}).status_code == 200
    assert client.get("/incidents").status_code == 200
    assert "motdepasse1" not in (app_state.store.base_dir.parent / "users.json").read_text()


def test_change_password(client: TestClient):
    client.post("/auth/register", json={"username": "fanny", "password": "motdepasse1"})
    bad = client.post("/auth/password", json={"current": "faux-mot-de-passe", "new": "nouveau-mdp-2"})
    assert bad.status_code == 403
    assert client.post("/auth/password", json={"current": "motdepasse1", "new": "court"}).status_code == 422
    assert client.post("/auth/password", json={"current": "motdepasse1", "new": "nouveau-mdp-2"}).status_code == 200
    client.post("/auth/logout")
    assert client.post("/auth/login", json={"username": "fanny", "password": "motdepasse1"}).status_code == 401
    assert client.post("/auth/login", json={"username": "fanny", "password": "nouveau-mdp-2"}).status_code == 200


PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def test_profile_photo_upload_and_read(client: TestClient):
    client.post("/auth/register", json={"username": "gael", "password": "motdepasse1"})
    assert client.get("/auth/me").json()["has_photo"] is False
    assert client.get("/auth/photo").status_code == 404
    # the type is read from the bytes, not trusted from the file name or the header
    fake = client.post("/auth/photo", files={"file": ("x.png", b"<script>alert(1)</script>", "image/png")})
    assert fake.status_code == 422
    ok = client.post("/auth/photo", files={"file": ("moi.png", PNG_1PX, "image/png")})
    assert ok.status_code == 200
    assert client.get("/auth/me").json()["has_photo"] is True
    r = client.get("/auth/photo")
    assert r.status_code == 200 and r.content == PNG_1PX and r.headers["content-type"] == "image/png"


def test_register_validation_and_duplicates(client: TestClient):
    assert client.post("/auth/register", json={"username": "a", "password": "motdepasse1"}).status_code == 422
    assert client.post("/auth/register", json={"username": "bob", "password": "court"}).status_code == 422
    assert client.post("/auth/register", json={"username": "bob", "password": "motdepasse1"}).status_code == 200
    assert client.post("/auth/register", json={"username": "bob", "password": "autremotdepasse"}).status_code == 409


def test_lockout_after_repeated_failures(client: TestClient):
    client.post("/auth/register", json={"username": "carol", "password": "motdepasse1"})
    client.post("/auth/logout")
    for _ in range(auth.LOCK_AFTER):
        assert client.post("/auth/login", json={"username": "carol", "password": "nope"}).status_code == 401
    assert client.post("/auth/login", json={"username": "carol", "password": "motdepasse1"}).status_code == 429


def test_tampered_or_expired_token_rejected(client: TestClient):
    client.post("/auth/register", json={"username": "dave", "password": "motdepasse1"})
    token = auth.make_token("dave")
    assert auth.read_token(token) == "dave"
    assert auth.read_token(token[:-2] + "00") is None
    assert auth.read_token(token, now=1e12) is None  # far future: expired
    client.cookies.set(auth.COOKIE, token[:-2] + "00")
    assert client.get("/incidents").status_code == 401


def test_cross_site_write_refused(client: TestClient):
    client.post("/auth/register", json={"username": "erin", "password": "motdepasse1"})
    r = client.delete("/incidents/" + "a" * 32, headers={"Origin": "http://evil.example"})
    assert r.status_code == 403
