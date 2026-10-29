"""Doctrine retriever wrapping Firefighter-RAG with citation attachment and fake fallback (T-2, T-26; F-6, FR-39, FR-40)."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import IO, Protocol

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


class DoctrineUnavailable(RuntimeError):
    """The RAG worker failed to start, crashed, or timed out."""


_WORKER = Path(__file__).with_name("rag_worker.py")


class DoctrineRetriever:
    """Wraps FirefighterRAGEngine through one long-lived worker process (FR-39, FR-40).

    The engine needs CUDA and its own venv, so it runs in a subprocess started lazily on
    the first query and kept alive (models and Qdrant lock loaded once). Calls are serialized.
    """

    def __init__(
        self,
        repo_path: Path | str = r"D:\DATA\firefighter-rag",
        python_path: Path | str | None = None,
        rerank: bool = True,
        start_timeout_s: float = 180.0,
        query_timeout_s: float = 60.0,
    ) -> None:
        self.repo_path = Path(repo_path)
        self.registry = CitationRegistry()
        self.rerank = rerank
        self.start_timeout_s = start_timeout_s
        self.query_timeout_s = query_timeout_s
        self.last_error: str | None = None

        if python_path is not None:
            self.python_path = Path(python_path)
        else:
            rag_venv = self.repo_path / ".venv" / "Scripts" / "python.exe"
            self.python_path = rag_venv if rag_venv.exists() else Path(sys.executable)

        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._out: queue.Queue[dict | None] = queue.Queue()
        self._stderr: IO[str] | None = None

    def _start(self) -> None:
        self._stderr = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        self._out = queue.Queue()
        proc = subprocess.Popen(
            [str(self.python_path), "-u", str(_WORKER), str(self.repo_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._stderr,
            text=True,
            encoding="utf-8",
            cwd=self.repo_path,
            env={**os.environ, "HF_HUB_OFFLINE": "1"},  # models are cached; skip the slow hub round-trips
        )
        self._proc = proc
        out = self._out

        def pump() -> None:
            for line in proc.stdout:  # type: ignore[union-attr]
                try:
                    out.put(json.loads(line))
                except json.JSONDecodeError:
                    continue
            out.put(None)

        threading.Thread(target=pump, daemon=True).start()
        self._read(self.start_timeout_s)  # {"ready": true}

    def _read(self, timeout: float) -> dict:
        msg = self._out.get(timeout=timeout)
        if msg is None:
            raise RuntimeError("worker exited")
        return msg

    def _stderr_tail(self) -> str:
        if self._stderr is None:
            return ""
        self._stderr.seek(0)
        return self._stderr.read()[-1500:]

    def close(self) -> None:
        proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait()

    def retrieve(
        self,
        query: str,
        k: int = 3,
        rule_id: str | None = None,
        finding_ids: list[str] | None = None,
    ) -> list[DoctrinePassage]:
        """Query RAG engine and return DoctrinePassages with unique citation IDs."""
        with self._lock:
            try:
                if self._proc is None or self._proc.poll() is not None:
                    self._start()
                assert self._proc is not None and self._proc.stdin is not None
                self._proc.stdin.write(json.dumps({"query": query, "k": k, "rerank": self.rerank}) + "\n")
                self._proc.stdin.flush()
                resp = self._read(self.query_timeout_s)
                if "error" in resp:
                    raise RuntimeError(resp["error"])
            except Exception as e:  # noqa: BLE001 - any failure leaves the worker in an unknown state
                detail = f"{type(e).__name__}: {e} {self._stderr_tail()}".strip()
                self.close()
                self.last_error = detail
                raise DoctrineUnavailable(detail) from e
            self.last_error = None

        passages: list[DoctrinePassage] = []
        for item in resp["passages"]:
            cid = self.registry.get_citation_id(item["source_file"], item["title"], item["section"])
            passages.append(DoctrinePassage(**item, citation_id=cid, query=query, rule_id=rule_id, finding_ids=finding_ids or []))
        return passages
