from rag_cards import search


def test_bge_failure_falls_back_to_llm_reranker(monkeypatch):
    def boom(query, hits):
        raise RuntimeError("CUDA out of memory")

    monkeypatch.setattr(search, "RERANKER", "bge")
    monkeypatch.setattr(search, "rerank_bge", boom)
    monkeypatch.setattr(search, "rerank_llm", lambda q, h, m: ["llm", *h])
    assert search.rerank("q", ["a"]) == ["llm", "a"]
    assert search.RERANKER == "llm"  # later calls skip the failing model
