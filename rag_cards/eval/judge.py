"""python -m rag_cards.eval.judge -> answer@1/@5 of the production search (fused + LLM rerank, top 5) on all eval sets.

A passage counts when the judge says it contains the expected answer. The judge reads the same 2,400-char window as the
answer LLM (a 1,500-char cut missed rules further down a section). Calibration line first: yes-rate on random passages."""
import json
import random
from pathlib import Path

import httpx
import yaml

from rag_cards import search

HERE = Path(__file__).parent
INDEPENDENT = Path("D:/DATA/firefighter-rag/eval_questions.json")  # older engine's set, read-only
JUDGE = ("Réponse attendue : « {a} »\nPassage : « {p} »\n"
         "Le passage contient-il l'information principale de la réponse attendue ? Réponds uniquement par oui ou non.")
WINDOW = 2400


def judge(expected: str, passage: str) -> bool:
    r = httpx.post(f"{search.OLLAMA}/api/chat", timeout=120, json={
        "model": "qwen3.5:4b", "stream": False, "think": False, "options": {"num_ctx": search.LLM_CTX, "temperature": 0, "num_predict": 3},
        "messages": [{"role": "user", "content": JUDGE.format(a=expected, p=passage[:WINDOW])}]})
    return r.json()["message"]["content"].strip().lower().startswith("oui")


def sets() -> dict[str, list[tuple[str, str]]]:
    """(question, expected answer) per set; the gold sentence is the expected answer where there is no answer text."""
    out = {"tuned": [(q["q"], q.get("sentence") or q["gold"]) for q in yaml.safe_load((HERE / "questions.yaml").read_text(encoding="utf-8"))],
           "held-out": [(q["q"], q["sentence"]) for q in yaml.safe_load((HERE / "heldout.yaml").read_text(encoding="utf-8"))],
           "scenarios": [(q["q"], q["expected"]) for q in yaml.safe_load((HERE / "scenarios.yaml").read_text(encoding="utf-8"))]}
    if INDEPENDENT.exists():
        docs = {c["doc"].lower() for c in search.load()[0]}
        items = json.loads(INDEPENDENT.read_text(encoding="utf-8"))
        out["independent"] = [(i["question"], i["answer"]) for i in items
                              if any(i["source_document"].replace(".pdf", "").lower().replace("-v2", "")[:30] in d for d in docs)]
    return out


def main() -> None:
    chunks = search.load()[0]
    random.seed(1)
    probe = sets()["scenarios"][:20]
    fp = sum(judge(a, random.choice(chunks)["text"]) for _, a in probe)
    print(f"judge calibration: yes on {fp}/{len(probe)} random passages")
    for name, qs in sets().items():
        a1 = a5 = 0
        for q, expected in qs:
            hits = search.rerank(q, search.search(q, k=10))[:5]
            ok = [judge(expected, search.parent_text(h, WINDOW)) for h in hits]
            a1 += ok[0]
            a5 += any(ok)
        print(f"{name:12} n={len(qs):3} answer@1 {a1 / len(qs):.0%} answer@5 {a5 / len(qs):.0%}", flush=True)


if __name__ == "__main__":
    main()
