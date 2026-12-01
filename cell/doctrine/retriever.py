"""Doctrine retriever contract: passages, citation ids, unavailable state (T-2, T-26; F-6, FR-39, FR-40)."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field


class DoctrinePassage(BaseModel):
    """Passage of French fire doctrine with citation metadata (FR-40)."""

    citation_id: str  # e.g. "D1", "D2"
    text: str
    source_file: str
    title: str
    section: str
    cosine_score: float = 0.0
    rerank_score: float | None = None
    query: str = ""
    rule_id: str | None = None
    finding_ids: list[str] = Field(default_factory=list)


class DoctrineRetrieverProtocol(Protocol):
    """Protocol for doctrine retrievers."""

    def retrieve(
        self,
        query: str,
        k: int = 3,
        rule_id: str | None = None,
        finding_ids: list[str] | None = None,
    ) -> list[DoctrinePassage]:
        """Retrieve passages matching query."""
        ...


class CitationRegistry:
    """Assigns stable citation IDs (D1, D2, ...) per (source_file, title, section) within a run."""

    def __init__(self) -> None:
        self._keys_to_id: dict[tuple[str, str, str], str] = {}
        self._counter = 1

    def get_citation_id(self, source_file: str, title: str, section: str) -> str:
        key = (source_file.strip(), title.strip(), section.strip())
        if key not in self._keys_to_id:
            cit_id = f"D{self._counter}"
            self._keys_to_id[key] = cit_id
            self._counter += 1
        return self._keys_to_id[key]

    def seed(self, passages: list[DoctrinePassage]) -> None:
        """Adopt the ids of already-saved passages so new ones continue the numbering."""
        for p in passages:
            self._keys_to_id[(p.source_file.strip(), p.title.strip(), p.section.strip())] = p.citation_id
            self._counter = max(self._counter, int(p.citation_id.lstrip("D")) + 1)

    def reset(self) -> None:
        self._keys_to_id.clear()
        self._counter = 1


class DoctrineUnavailable(RuntimeError):
    """The doctrine engine is disabled, unreachable, or failed."""


class DisabledRetriever:
    """`rag.enabled: false`: every query reports doctrine as unavailable, so briefs say so instead of citing anything."""

    last_error = "RAG désactivé (rag.enabled: false)"

    def retrieve(self, query: str, k: int = 3, rule_id: str | None = None, finding_ids: list[str] | None = None) -> list[DoctrinePassage]:
        raise DoctrineUnavailable(self.last_error)
