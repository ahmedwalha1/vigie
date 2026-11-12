"""Contextual retrieval: one LLM sentence per chunk saying what it covers in its document, prefixed to its pieces at index time.
Resumable cache in work/context.jsonl (chunk id -> sentence)."""
import json
import time

import httpx

from . import pdf_pages
from .search import LLM_CTX, OLLAMA

MODEL = "qwen3.5:4b"
CACHE = pdf_pages.WORK / "context.jsonl"
PROMPT = ("Document : {header}\nPassage :\n{text}\n\n"
          "En une seule phrase de 30 mots maximum, en français, dis de quoi traite ce passage dans ce document, en nommant le sujet "
          "précis (fonction, moyen, phase, risque, organisation). Ne recopie pas le passage et n'ajoute aucun chiffre.")


def load() -> dict[str, str]:
    return {r["id"]: r["context"] for r in map(json.loads, CACHE.open(encoding="utf-8"))} if CACHE.exists() else {}


def generate(chunks: list[dict]) -> int:
    done, n, t0 = load(), 0, time.time()
    with CACHE.open("a", encoding="utf-8") as f:
        for c in chunks:
            if c["id"] in done:
                continue
            r = httpx.post(f"{OLLAMA}/api/chat", timeout=300, json={
                "model": MODEL, "stream": False, "think": False, "options": {"num_ctx": LLM_CTX, "temperature": 0, "num_predict": 70},
                "messages": [{"role": "user", "content": PROMPT.format(header=c["header"], text=c["text"][:2500])}]}).json()
            sentence = " ".join(r.get("message", {}).get("content", "").split())
            f.write(json.dumps({"id": c["id"], "context": sentence}, ensure_ascii=False) + "\n")
            f.flush()
            n += 1
    print(f"{n} contexts written in {time.time() - t0:.0f} s")
    return n
