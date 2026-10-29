"""DoctrineRetriever worker IPC against a stub engine (no GPU, no Qdrant)."""

import sys
import textwrap

import pytest

from cell.doctrine.retriever import DoctrineRetriever, DoctrineUnavailable


@pytest.fixture
def stub_repo(tmp_path):
    (tmp_path / "rag_engine.py").write_text(textwrap.dedent("""
        from dataclasses import dataclass

        @dataclass
        class Chunk:
            text: str
            source_file: str = "S.pdf"
            title: str = "T"
            section: str = "sec"
            cosine_score: float = 0.5
            rerank_score: float | None = None

        class FirefighterRAGEngine:
            def __init__(self):
                print("banner on stdout")
            def retrieve(self, q, rerank, final_k):
                if q == "boom":
                    raise ValueError("bad")
                return [Chunk(f"{q}-{i}", section=f"s{i}", rerank_score=1.0 if rerank else None) for i in range(final_k)]
            def close(self):
                pass
    """), encoding="utf-8")
    return tmp_path


def test_worker_is_reused_and_returns_passages(stub_repo):
    r = DoctrineRetriever(stub_repo, python_path=sys.executable, start_timeout_s=30, query_timeout_s=10)
    try:
        first = r.retrieve("a", k=2, rule_id="x", finding_ids=["f1"])
        pid = r._proc.pid
        second = r.retrieve("b", k=1)
        assert r._proc.pid == pid
        assert [p.citation_id for p in first] == ["D1", "D2"]
        assert first[0].rerank_score == 1.0 and first[0].finding_ids == ["f1"]
        assert second[0].text == "b-0"
    finally:
        r.close()


def test_engine_error_raises_and_next_call_restarts(stub_repo):
    r = DoctrineRetriever(stub_repo, python_path=sys.executable, start_timeout_s=30, query_timeout_s=10)
    try:
        with pytest.raises(DoctrineUnavailable):
            r.retrieve("boom")
        assert r.last_error
        assert r.retrieve("ok", k=1)[0].text == "ok-0"
        assert r.last_error is None
    finally:
        r.close()
