"""What containers rely on: env-driven config, the rag service contract, its HTTP client, accounts in PostgreSQL."""

import os

import httpx
import pytest

from cell.config import load_config
from cell.doctrine.cards_retriever import RagHttpRetriever
from cell.doctrine.retriever import DoctrineUnavailable

HIT = {"doc": "GDO", "title": "GDO Feux de forêts", "header": "GDO > 4.3 (p.102)", "text": "Le confinement est la règle.", "cosine": 0.69}


def test_env_overrides_urls_and_remaps_host_paths(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://ollama:11434")
    monkeypatch.setenv("RAG_URL", "http://rag:8002")
    monkeypatch.setenv("CELL_PATH_PREFIX_MAP", "//nas70b642/data=/nas;D:/osm=/osm")
    cfg = load_config()
    assert cfg.llm.ollama_host == "http://ollama:11434" and cfg.rag.url == "http://rag:8002"
    assert cfg.paths.dem.startswith("/nas/terrain/") and cfg.paths.osm_dir.startswith("/osm/")
    assert cfg.paths.vegetation["pin"].raster.startswith("/nas/vegetation/")


def _client(handler) -> RagHttpRetriever:
    r = RagHttpRetriever("http://rag:8002")
    r._http = httpx.Client(base_url="http://rag:8002", transport=httpx.MockTransport(handler))
    return r


def test_http_retriever_numbers_citations_and_sends_query():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["path"], seen["body"] = req.url.path, req.read()
        return httpx.Response(200, json={"hits": [HIT]})

    r = _client(handler)
    out = r.retrieve("campings", k=1, rule_id="r1", finding_ids=["f1"])
    assert seen["path"] == "/search" and b"campings" in seen["body"]
    assert out[0].citation_id == "D1" and out[0].title == "GDO Feux de forêts" and out[0].rule_id == "r1"
    assert r.retrieve("campings", k=1)[0].citation_id == "D1"  # same passage, same id


def test_http_retriever_reports_service_down():
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("rag is down", request=req)

    r = _client(handler)
    with pytest.raises(DoctrineUnavailable):
        r.retrieve("q")
    assert "ConnectError" in (r.last_error or "")


def test_rag_service_search_and_cards(monkeypatch):
    from fastapi.testclient import TestClient

    from rag_cards import search
    from rag_service.app import app

    monkeypatch.setattr(search, "search", lambda q, k=5, filters=None: [{**HIT, "tags": {"title": HIT["title"]}}])
    c = TestClient(app)
    r = c.post("/search", json={"query": "campings", "k": 1, "rerank": False})
    assert r.status_code == 200 and r.json()["hits"][0]["doc"] == "GDO"
    r = c.post("/cards", json={"situation": {}})
    assert r.status_code == 200 and set(r.json()) == {"cards", "markdown"}


@pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="needs a PostgreSQL: DATABASE_URL=postgresql://...")
def test_accounts_in_postgres():
    import psycopg

    from cell.auth import user_add, user_get

    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS users")
    assert user_get("alice@example.org") is None
    assert user_add("alice@example.org", "scrypt$aa$bb", "2026-11-12T10:00:00") is True
    assert user_add("alice@example.org", "other", "x") is False  # taken
    assert user_get("alice@example.org")["hash"] == "scrypt$aa$bb"
