"""python -m rag_cards.eval.run [--rerank] [--pool N] [--heldout] -> recall@1/5, MRR@10, latency of search().
Default set: eval/questions.yaml (drafted, used for tuning). --heldout: eval/heldout.yaml (random sentences, never tuned on)."""
import statistics
import sys
import time
from pathlib import Path

import yaml

from rag_cards import search
from rag_cards.validate import norm


def main() -> None:
    name = "heldout.yaml" if "--heldout" in sys.argv else "questions.yaml"
    qs = yaml.safe_load((Path(__file__).parent / name).read_text(encoding="utf-8"))
    search.load()
    search.search("échauffement")  # warm the embedding model
    pool = int(sys.argv[sys.argv.index("--pool") + 1]) if "--pool" in sys.argv else 10  # candidates given to the reranker
    ranks, ms = [], []
    for q in qs:
        t = time.perf_counter()
        hits = search.search(q["q"], k=pool)
        if "--rerank" in sys.argv:
            hits = search.rerank(q["q"], hits)[:10]
        ms.append((time.perf_counter() - t) * 1000)
        rank = next((i + 1 for i, h in enumerate(hits) if h["doc"] == q["doc"] and norm(q["gold"]) in norm(h["text"])), None)
        ranks.append(rank)
        if rank is None or rank > 5:
            print(f"miss ({rank}): {q['q']}  -> top: {hits[0]['header'][:90]}")
    n = len(qs)
    print(f"\n{n} questions | recall@1 {sum(r == 1 for r in ranks) / n:.0%} | recall@5 {sum(bool(r and r <= 5) for r in ranks) / n:.0%}"
          f" | MRR@10 {sum(1 / r for r in ranks if r) / n:.2f} | median {statistics.median(ms):.0f} ms, max {max(ms):.0f} ms")


if __name__ == "__main__":
    main()
