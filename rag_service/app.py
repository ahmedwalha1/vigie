"""The doctrine engine as an HTTP service. Imports rag_cards only: the backend image never needs the index or numpy.

Run: uvicorn rag_service.app:app --port 8002
"""
import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from rag_cards import search
from rag_cards.applicable import applicable

app = FastAPI(title="Vigie doctrine engine")


class SearchRequest(BaseModel):
    query: str
    k: int = 3
    rerank: bool = True


class CardsRequest(BaseModel):
    situation: dict
    horizon_min: float | None = None


@app.get("/health")
def health() -> dict:
    """Index loaded? Ollama reachable? (the container healthcheck and the backend read this)"""
    try:
        ollama = httpx.get(f"{search.OLLAMA}/api/tags", timeout=3).status_code == 200
    except httpx.HTTPError:
        ollama = False
    return {"status": "ok", "chunks": len(search.load()[0]), "ollama_reachable": ollama}


@app.post("/search")
def do_search(req: SearchRequest) -> dict:
    try:
        hits = search.retrieve(req.query, k=req.k, rerank_hits=req.rerank)
    except httpx.HTTPError as e:
        raise HTTPException(503, f"Ollama indisponible : {type(e).__name__}: {e}") from e
    return {"hits": [{"doc": h["doc"], "title": h["tags"].get("title", h["doc"]), "header": h["header"], "text": h["text"],
                      "cosine": h["cosine"]} for h in hits]}


@app.post("/cards")
def do_cards(req: CardsRequest) -> dict:
    return applicable(req.situation, req.horizon_min)
