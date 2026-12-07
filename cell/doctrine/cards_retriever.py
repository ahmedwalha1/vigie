"""Doctrine retrievers backed by `rag_cards`: in-process (dev) or through the rag service over HTTP (containers)."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from cell.doctrine.retriever import CitationRegistry, DoctrinePassage, DoctrineUnavailable

CARD_RULE = "card:"  # rule_id prefix of a passage that comes from a matched card, not from a search


def _passages(registry: CitationRegistry, hits: list[dict], query: str, rule_id: str | None, finding_ids: list[str] | None) -> list[DoctrinePassage]:
    return [
        DoctrinePassage(
            citation_id=registry.get_citation_id(h["doc"], h["title"], h["header"]), text=h["text"], source_file=h["doc"],
            title=h["title"], section=h["header"], cosine_score=h["cosine"], query=query, rule_id=rule_id, finding_ids=finding_ids or [],
        )
        for h in hits
    ]


class RagCardsRetriever:
    """Runs rag_cards inside this process: Ollama does embedding and rerank, the index loads on first use."""

    def __init__(self, rerank: bool = True) -> None:
        self.registry = CitationRegistry()
        self.rerank = rerank
        self.last_error: str | None = None

    def retrieve(self, query: str, k: int = 3, rule_id: str | None = None, finding_ids: list[str] | None = None) -> list[DoctrinePassage]:
        from rag_cards import search  # lazy: the backend image does not ship rag_cards

        try:
            hits = search.retrieve(query, k=k, rerank_hits=self.rerank)
        except (httpx.HTTPError, OSError) as e:
            self.last_error = f"{type(e).__name__}: {e}"
            raise DoctrineUnavailable(self.last_error) from e
        self.last_error = None
        hits = [{**h, "title": h["tags"].get("title", h["doc"])} for h in hits]
        return _passages(self.registry, hits, query, rule_id, finding_ids)

    def cards(self, situation: dict, horizon_min: float | None = None) -> dict:
        from rag_cards.applicable import applicable

        return applicable(situation, horizon_min)


class RagHttpRetriever:
    """Same contract through the rag service (`rag.url` / $RAG_URL): the backend holds no index and no GPU."""

    def __init__(self, url: str, rerank: bool = True, timeout_s: float = 300.0) -> None:
        self.registry = CitationRegistry()
        self.rerank = rerank
        self.last_error: str | None = None
        self._http = httpx.Client(base_url=url.rstrip("/"), timeout=timeout_s)  # first call loads the models: be patient

    def _post(self, path: str, body: dict) -> dict:
        try:
            r = self._http.post(path, json=body)
            r.raise_for_status()
        except httpx.HTTPError as e:
            self.last_error = f"{type(e).__name__}: {e}"
            raise DoctrineUnavailable(self.last_error) from e
        self.last_error = None
        return r.json()

    def retrieve(self, query: str, k: int = 3, rule_id: str | None = None, finding_ids: list[str] | None = None) -> list[DoctrinePassage]:
        hits = self._post("/search", {"query": query, "k": k, "rerank": self.rerank})["hits"]
        return _passages(self.registry, hits, query, rule_id, finding_ids)

    def cards(self, situation: dict, horizon_min: float | None = None) -> dict:
        return self._post("/cards", {"situation": situation, "horizon_min": horizon_min})


def card_passages(retriever: Any, situation: dict, registry: CitationRegistry, horizon_min: float | None = None, cap: int = 6) -> list[DoctrinePassage]:
    """Cards the data triggers (matched by code, cut at the analysis window) as passages for the LLM: the verbatim quote is the
    text, `query` says which data fired the rule. Same [D#] ids as search passages, so validation and exports need no change."""
    cards = getattr(retriever, "cards", None)  # the disabled retriever and the test fake have none
    if cards is None:
        return []
    try:
        found = cards(situation, horizon_min)["cards"]
    except Exception:  # noqa: BLE001 - the brief and the chat still work from the searched doctrine
        logging.getLogger(__name__).warning("card matching failed", exc_info=True)
        return []
    out = []
    for c in [c for c in found if c["applies"]][:cap]:
        section = f"{c['section']} (fiche {c['id']})".strip()  # own key per card: two rules of one section keep two ids
        out.append(DoctrinePassage(
            citation_id=registry.get_citation_id(c["doc"], c["title"], section), text=c["quote"], source_file=c["doc"],
            title=c["title"], section=section, rule_id=CARD_RULE + c["id"],
            query=c["statement"] + (f" Déclenchée par : {c['why']}." if c["why"] else ""),
        ))
    return out
