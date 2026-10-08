"""Doctrine retriever wrapping Firefighter-RAG with citation attachment and fake fallback (T-2, T-26; F-6, FR-39, FR-40)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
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

    def reset(self) -> None:
        self._keys_to_id.clear()
        self._counter = 1


class FakeRetriever:
    """Deterministic fake retriever for fast testing and CPU environments (FR-39)."""

    def __init__(self) -> None:
        self.registry = CitationRegistry()
        self.query_history: list[str] = []

    def retrieve(
        self,
        query: str,
        k: int = 3,
        rule_id: str | None = None,
        finding_ids: list[str] | None = None,
    ) -> list[DoctrinePassage]:
        self.query_history.append(query)
        f_ids = finding_ids or []

        q_lower = query.lower()
        passages: list[DoctrinePassage] = []

        if "cheminee" in q_lower or "talweg" in q_lower:
            cid = self.registry.get_citation_id("GDO_FDF_2020.pdf", "Topographie et aérologie", "Talwegs étroits")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text="L'effet de cheminée accélère la propagation dans les talwegs étroits alignés dans le vent. Interdiction d'engager des moyens dans le fond de thalweg.",
                    source_file="GDO_FDF_2020.pdf",
                    title="Topographie et aérologie",
                    section="Talwegs étroits",
                    cosine_score=0.88,
                    rerank_score=0.94,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )
        elif "vent" in q_lower or "bascule" in q_lower:
            cid = self.registry.get_citation_id("GDO_FDF_2020.pdf", "Aérologie", "Bascule de vent")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text="En cas de bascule de vent prévue, anticiper la transformation du flanc en nouvelle tête de feu et sécuriser les personnels sur les flancs exposés.",
                    source_file="GDO_FDF_2020.pdf",
                    title="Aérologie",
                    section="Bascule de vent",
                    cosine_score=0.85,
                    rerank_score=0.91,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )
        elif "evacuation" in q_lower or "erp" in q_lower or "ecole" in q_lower:
            cid = self.registry.get_citation_id("GTO_ERP_2019.pdf", "Protection des populations", "Évacuation des ERP")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text="Pour les ERP et écoles, le confinement sur place dans des bâtiments étanches est privilégié si la fenêtre d'évacuation est inférieure au délai d'acheminement.",
                    source_file="GTO_ERP_2019.pdf",
                    title="Protection des populations",
                    section="Évacuation des ERP",
                    cosine_score=0.89,
                    rerank_score=0.96,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )
        else:
            cid = self.registry.get_citation_id("GDO_General.pdf", "Tactique opérationnelle", "Sécurité des équipes")
            passages.append(
                DoctrinePassage(
                    citation_id=cid,
                    text=f"Mesures doctrinales et règles d'engagement de sécurité civile relatives à : {query}.",
                    source_file="GDO_General.pdf",
                    title="Tactique opérationnelle",
                    section="Sécurité des équipes",
                    cosine_score=0.75,
                    rerank_score=0.80,
                    query=query,
                    rule_id=rule_id,
                    finding_ids=f_ids,
                )
            )

        return passages[:k]


class DoctrineRetriever:
    """Wraps FirefighterRAGEngine via IPC or in-process (FR-39, FR-40)."""

    def __init__(
        self,
        repo_path: Path | str = r"D:\DATA\firefighter-rag",
        python_path: Path | str | None = None,
    ) -> None:
        self.repo_path = Path(repo_path)
        self.registry = CitationRegistry()

        if python_path is not None:
            self.python_path = Path(python_path)
        else:
            rag_venv = self.repo_path / ".venv" / "Scripts" / "python.exe"
            if rag_venv.exists():
                self.python_path = rag_venv
            else:
                self.python_path = Path(sys.executable)

    def retrieve(
        self,
        query: str,
        k: int = 3,
        rule_id: str | None = None,
        finding_ids: list[str] | None = None,
    ) -> list[DoctrinePassage]:
        """Query RAG engine and return DoctrinePassages with unique citation IDs."""
        f_ids = finding_ids or []
        script = f"""
import sys, json
sys.path.insert(0, r"{self.repo_path}")
from rag_engine import FirefighterRAGEngine
engine = FirefighterRAGEngine()
chunks = engine.retrieve({json.dumps(query)}, rerank=False, final_k={k})
out = []
for c in chunks:
    out.append({{
        "text": c.text,
        "source_file": c.source_file,
        "title": c.title,
        "section": c.section,
        "cosine_score": float(c.cosine_score),
        "rerank_score": float(c.rerank_score) if c.rerank_score is not None else None,
    }})
print("__OUTPUT_JSON__:" + json.dumps(out))
"""
        try:
            res = subprocess.run(
                [str(self.python_path), "-c", script],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                check=False,
            )
            raw = res.stdout
            if "__OUTPUT_JSON__:" not in raw:
                # Fallback to empty if error
                return []
            payload_str = raw.split("__OUTPUT_JSON__:", 1)[1].strip()
            # If extra lines follow after JSON:
            if "\n" in payload_str:
                payload_str = payload_str.split("\n", 1)[0].strip()
            raw_list = json.loads(payload_str)

            passages: list[DoctrinePassage] = []
            for item in raw_list:
                cid = self.registry.get_citation_id(
                    item.get("source_file", "Inconnu"),
                    item.get("title", "GDO"),
                    item.get("section", "Tactique"),
                )
                passages.append(
                    DoctrinePassage(
                        citation_id=cid,
                        text=item.get("text", ""),
                        source_file=item.get("source_file", "Inconnu"),
                        title=item.get("title", "GDO"),
                        section=item.get("section", "Tactique"),
                        cosine_score=item.get("cosine_score", 0.0),
                        rerank_score=item.get("rerank_score"),
                        query=query,
                        rule_id=rule_id,
                        finding_ids=f_ids,
                    )
                )
            return passages
        except Exception:
            return []
