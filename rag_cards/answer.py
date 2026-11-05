"""Chat answer with two System 1 gates (code, no second model) around one local LLM call.

gate 1 (before the LLM): best passage cosine < GATE -> no doctrine found, the LLM is not called (one query rewrite first).
gate 2 (after the LLM): every sentence must cite a passage, and its numbers must appear in a cited passage.
"""
import re
import time

import httpx

from . import search
from .validate import norm, numbers

MODEL = "qwen3.5:4b"
GATE = 0.58  # best piece cosine: 60 on-topic eval questions >= 0.62, off-topic <= 0.552 (2026-11-04, 200-char pieces)
PASSAGE_CHARS = 2400  # 5 passages ~ 3.5k tokens, inside num_ctx 6144
NO_DOCTRINE = "Aucune doctrine trouvée dans le corpus pour cette question."

PROMPT = """Tu es l'assistant doctrine d'une cellule anticipation feux de forêts. Réponds en français, en 3 à 6 phrases, uniquement à partir des passages ci-dessous.
Règles :
- Chaque phrase se termine par la ou les sources entre crochets, par exemple [D1] ou [D2][D3].
- N'écris aucun chiffre qui n'est pas dans les passages.
- Si les passages ne répondent pas à la question, réponds seulement : « Non précisé dans la doctrine disponible. »
- C'est une aide à la décision : ne donne pas d'ordre.

Question : {q}

Passages :
{passages}"""


def _chat(prompt: str, max_tokens: int = 600) -> str:
    r = httpx.post(f"{search.OLLAMA}/api/chat", timeout=300, json={
        "model": MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False, "think": False,
        "options": {"num_ctx": search.LLM_CTX, "temperature": 0, "num_predict": max_tokens}})
    r.raise_for_status()
    return r.json()["message"]["content"].strip()


def check_citations(answer: str, passages: dict[str, str]) -> list[str]:
    """Gate 2: sentences without a valid citation, or with a number absent from their cited passages."""
    flags = []
    for sent in re.split(r"(?<=[.!?»])\s+", answer.strip()):
        ids = re.findall(r"\[(D\d+)\]", sent)
        if not re.search(r"\w{3}", sent) or norm(sent).startswith("non précisé"):
            continue
        if not ids or any(i not in passages for i in ids):
            flags.append(f"sans source valide : {sent}")
            continue
        cited = " ".join(norm(passages[i]) for i in ids)
        missing = {n for n in numbers(re.sub(r"\[D\d+\]", "", sent)) if n not in numbers(cited)}
        if missing:
            flags.append(f"chiffre absent des sources ({', '.join(sorted(missing))}) : {sent}")
    return flags


# Gate 0: best piece in our corpus vs best piece in the other missions' GDOs (search.build_scope). Threshold chosen 2026-11-05 on
# own sets only (60 wildfire questions accepted 97%, 15 off-topic refused 73%; the rest are non-fire questions gate 1 stops).
SCOPE_MARGIN = 0.04


def other_mission(question: str) -> str | None:
    """The other GDO this question belongs to, or None when our corpus is the closer match (or no scope index exists)."""
    vo, names = search.scope()
    if not names:
        return None
    _, vw, _, _ = search.load()
    v = search.embed([search.QUERY_PREFIX + question])[0]
    so = vo @ v
    return names[int(so.argmax())] if float((vw @ v).max() - so.max()) < SCOPE_MARGIN else None


def in_domain(question: str) -> bool:
    return other_mission(question) is None


def ask(question: str, filters: dict | None = None, k: int = 5, rerank: bool = True) -> dict:
    t0 = time.perf_counter()
    other = other_mission(question)
    if other:
        return {"answer": f"{NO_DOCTRINE} La question relève d'une autre mission (doctrine proche : {other}), hors du domaine feux de forêts.",
                "citations": [], "flags": [], "llm_called": False, "seconds": round(time.perf_counter() - t0, 1)}
    hits = search.search(question, k=2 * k, filters=filters)
    if not hits or max(h["cosine"] for h in hits) < GATE:  # one rewrite, then stop
        # the rewrite only clarifies the wording: asking for "wildfire vocabulary" turned an off-topic question into a fire one
        rewrite = _chat(f"Reformule cette question en une phrase claire, sans changer son sujet et sans y répondre : {question}", 60)
        hits = search.search(rewrite, k=2 * k, filters=filters)
        if not hits or max(h["cosine"] for h in hits) < GATE:
            return {"answer": NO_DOCTRINE, "citations": [], "flags": [], "llm_called": False, "seconds": round(time.perf_counter() - t0, 1)}
    hits = search.rerank(question, hits)[:k] if rerank else hits[:k]
    passages = {f"D{i + 1}": search.parent_text(h, PASSAGE_CHARS) for i, h in enumerate(hits)}
    block = "\n\n".join(f"[{cid}] {h['header']}\n{passages[cid]}" for cid, h in zip(passages, hits))
    answer = _chat(PROMPT.format(q=question, passages=block))
    citations = [{"citation_id": cid, "doc": h["doc"], "pages": h["pages"], "header": h["header"], "cosine": h["cosine"]}
                 for cid, h in zip(passages, hits)]
    return {"answer": answer, "citations": citations, "flags": check_citations(answer, passages), "llm_called": True,
            "seconds": round(time.perf_counter() - t0, 1)}
