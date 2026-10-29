"""Long-lived Firefighter-RAG worker (T-2). Runs in the RAG venv: JSON lines on stdin -> JSON lines on stdout.

Stdlib plus the engine only; never import `cell` here.
"""

import json
import sys


def main(repo_path: str) -> None:
    out = sys.stdout
    sys.stdout = sys.stderr  # the engine prints banners; keep stdout for the protocol
    sys.path.insert(0, repo_path)
    from rag_engine import FirefighterRAGEngine

    engine = FirefighterRAGEngine()
    out.write(json.dumps({"ready": True}) + "\n")
    out.flush()
    for line in sys.stdin:
        req = json.loads(line)
        try:
            chunks = engine.retrieve(req["query"], rerank=req["rerank"], final_k=req["k"])
            resp = {
                "passages": [
                    {
                        "text": c.text,
                        "source_file": c.source_file,
                        "title": c.title,
                        "section": c.section,
                        "cosine_score": float(c.cosine_score),
                        "rerank_score": None if c.rerank_score is None else float(c.rerank_score),
                    }
                    for c in chunks
                ]
            }
        except Exception as e:  # noqa: BLE001 - report to the parent, keep serving
            resp = {"error": repr(e)}
        out.write(json.dumps(resp) + "\n")
        out.flush()
    engine.close()


if __name__ == "__main__":
    main(sys.argv[1])
