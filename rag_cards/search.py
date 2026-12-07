"""Hybrid search over chunks: tag prefilter, BM25 + dense (qwen3-embedding via Ollama), reciprocal rank fusion."""
import importlib.util
import json
import logging
import math
import os
import re
import threading
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path

import httpx
import numpy as np

from . import pdf_pages

OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
EMBED_MODEL = "qwen3-embedding:0.6b"
LLM_CTX = 6144  # one context size for every LLM call: Ollama reloads the model when num_ctx changes
QUERY_PREFIX = "Instruct: Étant donné une question opérationnelle feux de forêts, retrouver les passages de doctrine qui y répondent\nQuery: "
INDEX = pdf_pages.WORK / "index"
RRF_K, POOL = 60, 50
STOP = set("le la les un une des de du d l et ou a au aux en dans par pour sur avec ce ces cette qui que quoi est sont se sa son ses il ils elle elles on ne pas plus être etre doit".split())


def embed(texts: list[str]) -> np.ndarray:
    # num_ctx: chunks are < 600 tokens; the model's 32k default takes 5 GB and spills to the CPU
    r = httpx.post(f"{OLLAMA}/api/embed", json={"model": EMBED_MODEL, "input": texts, "truncate": True,
                                                "options": {"num_ctx": 2048}}, timeout=600)
    r.raise_for_status()
    v = np.array(r.json()["embeddings"], dtype=np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def tokens(text: str) -> list[str]:
    """Lower case, no accents, stop words out, cut to 6 letters: a crude French stemmer ("confiner" ~ "confinement").
    Eval 2026-11-04: recall@5 63% -> 77% (5 letters 70%, 7 letters 67%)."""
    text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return [t[:6] for t in re.findall(r"[a-z0-9]+", text) if t not in STOP and (len(t) > 1 or t.isdigit())]


PIECE = 200  # chars, about one sentence: what is matched ("small"); the chunk and its section are what is returned ("big").
# Sweep 2026-11-04 (tuned / held-out recall@5): 500 87/67, 350 90/63, 250 87/70, 200 90/70, 150 83/70, 1 sentence 80/63.


def pieces(chunk: dict) -> list[str]:
    """Sentence-sized pieces of a text chunk; a table stays one piece. Matching ~200-char pieces instead of ~1,000-char
    chunks, eval 2026-11-04: tuned recall@1 40% -> 53%, held-out recall@1 27% -> 60%, recall@5 57% -> 70%."""
    if chunk["type"] != "text":
        return [chunk["text"][:1500]]
    out, cur = [], ""
    for s in (s for s in re.split(r"(?<=[.!?;:])\s+", chunk["text"]) if s.strip()):
        if cur and len(cur) + len(s) > PIECE:
            out.append(cur)
            cur = ""
        cur = f"{cur} {s}".strip()
    return out + [cur] if cur else out


def build(figures: bool = False, contexts: dict[str, str] | None = None, out: Path | None = None) -> int:
    """Embed every piece (chunk header [+ chunk context sentence] + piece) once; ponytail: brute-force cosine, use an ANN index
    above ~100k pieces. figures: also index the LLM diagram descriptions (off: in the pilot they lowered recall@5 73% -> 70%).
    contexts: context.py sentences (contextual retrieval). out: another index folder, for experiments."""
    files = [f for f in sorted((pdf_pages.WORK / "chunks").glob("*.jsonl")) if figures or not f.name.endswith(".figures.jsonl")]
    chunks = [json.loads(line) for f in files for line in f.open(encoding="utf-8")]
    owner, texts = [], []
    for i, c in enumerate(chunks):
        for p in pieces(c):
            owner.append(i)
            ctx = (contexts or {}).get(c["id"], "")
            texts.append(f"{c['header']}\n{ctx}\n{p}" if ctx else f"{c['header']}\n{p}")
    vecs = np.vstack([embed(texts[i:i + 64]) for i in range(0, len(texts), 64)])
    out = out or INDEX
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / "vectors.npy", vecs)
    np.save(out / "owner.npy", np.array(owner, dtype=np.int32))
    (out / "pieces.json").write_text(json.dumps(texts, ensure_ascii=False), encoding="utf-8")
    (out / "chunks.jsonl").write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks), encoding="utf-8")
    load.cache_clear()
    return len(chunks)


def build_scope() -> int:
    """Index the other missions' GDOs (registry `out_of_scope`, not ingested) in the same ~200-char pieces, so gate 0 can
    tell "this belongs to another GDO". Eval 2026-11-05 (threshold chosen on own sets, then tested on 51 independent questions)."""
    import yaml
    reg = yaml.safe_load((Path(__file__).parent / "registry.yaml").read_text(encoding="utf-8"))
    texts = []
    for name in reg.get("out_of_scope", []):
        for f in (Path(reg["out_of_scope_root"]) / name).glob("*.md"):
            for para in re.split(r"\n\s*\n", f.read_text(encoding="utf-8")):
                para = " ".join(para.split())
                if len(para) >= 60 and not para.startswith(("!", "|")):
                    texts += [f"{name}\n{p}" for p in pieces({"type": "text", "text": para})]
    vecs = np.vstack([embed(texts[i:i + 64]) for i in range(0, len(texts), 64)])
    np.save(INDEX / "scope.npy", vecs)
    (INDEX / "scope.json").write_text(json.dumps([t.split("\n", 1)[0] for t in texts], ensure_ascii=False), encoding="utf-8")
    scope.cache_clear()
    return len(texts)


@lru_cache(maxsize=1)
def scope() -> tuple[np.ndarray, list[str]]:
    """Other-mission piece vectors and their GDO name (empty when not built)."""
    if not (INDEX / "scope.npy").exists():
        return np.zeros((0, 1), dtype=np.float32), []
    return np.load(INDEX / "scope.npy"), json.loads((INDEX / "scope.json").read_text(encoding="utf-8"))


ACR = re.compile(r"^[A-Z][A-Z0-9]{1,7}$")


def acronyms() -> dict[str, str]:
    """Acronym -> expansion from the glossary pages ("COS : commandant ...", "| COS | ... |", or acronym and expansion on alternate lines)."""
    out: dict[str, str] = {}
    for f in (pdf_pages.WORK / "pages").glob("*.json"):
        for p in json.loads(f.read_text(encoding="utf-8"))["pages"]:
            if p["noise"] != "glossary":
                continue
            lines = [ln.strip(" |") for ln in p["text"].replace("\xa0", " ").splitlines() if ln.strip(" |-")]
            for i, ln in enumerate(lines):
                m = re.match(r"^([A-Z][A-Z0-9]{1,7})\s*(?::|\|)\s*(.{4,120})$", ln)
                if m:
                    out.setdefault(m.group(1), m.group(2).strip(" .|"))
                elif ACR.match(ln) and i + 1 < len(lines) and not ACR.match(lines[i + 1]) and len(lines[i + 1].split()) >= 2:
                    out.setdefault(ln, lines[i + 1].strip(" ."))
    return out


def expand(query: str, acr: dict[str, str]) -> str:
    """Query + expansions of its acronyms + acronyms of the expansions it spells out (keyword search only)."""
    words = {w.upper() for w in re.findall(r"\b\w{2,8}\b", query) if sum(ch.isupper() for ch in w) >= 2}  # "GAAr" too
    nq = query.lower()
    extra = [acr[w] for w in words if w in acr] + [a for a, e in acr.items() if len(e) > 10 and e.lower() in nq]
    return " ".join([query, *extra])


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.2, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = np.array([len(d) for d in docs], dtype=np.float32)
        self.avg = float(self.len.mean())
        df = Counter(t for d in self.tf for t in d)
        self.idf = {t: math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) for t, n in df.items()}

    def scores(self, query: list[str]) -> np.ndarray:
        s = np.zeros(len(self.tf), dtype=np.float32)
        norm = self.k1 * (1 - self.b + self.b * self.len / self.avg)
        for t in set(query):
            if t in self.idf:
                f = np.array([d.get(t, 0) for d in self.tf], dtype=np.float32)
                s += self.idf[t] * f * (self.k1 + 1) / (f + norm)
        return s


EXPAND = True  # acronym expansion of the keyword query


@lru_cache(maxsize=1)
def _acronyms() -> dict[str, str]:
    return acronyms()


@lru_cache(maxsize=1)
def load() -> tuple[list[dict], np.ndarray, np.ndarray, BM25]:
    """chunks, piece vectors, piece -> chunk index, BM25 over pieces."""
    chunks = [json.loads(line) for line in (INDEX / "chunks.jsonl").open(encoding="utf-8")]
    texts = json.loads((INDEX / "pieces.json").read_text(encoding="utf-8"))
    return chunks, np.load(INDEX / "vectors.npy"), np.load(INDEX / "owner.npy"), BM25([tokens(t) for t in texts])


def _per_chunk(scores: np.ndarray, owner: np.ndarray, n: int) -> np.ndarray:
    """A chunk scores as its best piece."""
    out = np.full(n, -np.inf, dtype=np.float32)
    np.maximum.at(out, owner, scores)
    return out


def _keep(c: dict, filters: dict) -> bool:
    """filters: {"tier": [1, 2], "level": [...], "topic": [...], "doc": [...]}; an untagged chunk passes a tag filter."""
    for key, allowed in filters.items():
        val = c["doc"] if key == "doc" else c["tags"].get(key)
        vals = val if isinstance(val, list) else [val]
        if allowed and vals and vals != [None] and not set(vals) & set(allowed):
            return False
    return True


def search(query: str, k: int = 5, filters: dict | None = None) -> list[dict]:
    """Top-k chunks, at most one per (doc, page); each hit carries its dense cosine for the relevance gate."""
    chunks, vecs, owner, bm25 = load()
    ok = np.array([_keep(c, filters or {}) for c in chunks])
    dense = _per_chunk(vecs @ embed([QUERY_PREFIX + query])[0], owner, len(chunks))
    lexical = _per_chunk(bm25.scores(tokens(expand(query, _acronyms()) if EXPAND else query)), owner, len(chunks))
    fused = np.zeros(len(chunks), dtype=np.float32)
    for s in (dense, lexical):
        order = [i for i in np.argsort(-s) if ok[i]][:POOL]
        for rank, i in enumerate(order):
            fused[i] += 1 / (RRF_K + rank + 1)
    hits, seen = [], set()
    for i in np.argsort(-fused):
        if fused[i] == 0 or len(hits) == k:
            break
        key = (chunks[i]["doc"], chunks[i]["pages"][0])
        if key not in seen:
            seen.add(key)
            hits.append({**chunks[i], "rrf": round(float(fused[i]), 4), "cosine": round(float(dense[i]), 3),
                         "bm25": round(float(lexical[i]), 2)})
    return hits


RERANK_SCHEMA = {"type": "object", "required": ["order"], "properties": {"order": {"type": "array", "items": {"type": "integer"}}}}


# "bge" (cross-encoder, `rerank` extra) when torch + transformers are installed, else "llm" (Ollama); RAG_RERANKER forces one.
RERANKER = os.environ.get("RAG_RERANKER") or ("bge" if all(importlib.util.find_spec(m) for m in ("torch", "transformers")) else "llm")
BGE_MODEL = "BAAI/bge-reranker-v2-m3"


@lru_cache(maxsize=1)
def _bge():
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForSequenceClassification.from_pretrained(BGE_MODEL, dtype=torch.float16 if dev == "cuda" else torch.float32)
    return AutoTokenizer.from_pretrained(BGE_MODEL), model.to(dev).eval(), torch  # fp16 on GPU: ~1.1 GB next to Ollama


def rerank_bge(query: str, hits: list[dict]) -> list[dict]:
    """Cross-encoder scores each (query, header + text) pair, highest first. ponytail: one batch of <=30 pairs."""
    tok, model, torch = _bge()
    pairs = [(query, f"{h['header']} {h['text']}") for h in hits]
    with torch.no_grad():
        enc = tok(pairs, padding=True, truncation=True, max_length=512, return_tensors="pt").to(model.device)
        scores = model(**enc).logits.view(-1).tolist()
    return [h for _, h in sorted(zip(scores, hits), key=lambda x: -x[0])]


def rerank(query: str, hits: list[dict], model: str = "qwen3.5:4b") -> list[dict]:
    global RERANKER
    if RERANKER == "bge":
        try:
            return rerank_bge(query, hits)
        except Exception:  # noqa: BLE001 - no model download, GPU out of memory...: switch to the LLM reranker for this process
            logging.getLogger(__name__).warning("bge reranker failed, using the LLM reranker", exc_info=True)
            RERANKER = "llm"
    return rerank_llm(query, hits, model)


def rerank_llm(query: str, hits: list[dict], model: str = "qwen3.5:4b") -> list[dict]:
    """The local LLM orders the hits in one call (no new dependency), +2 s per question. A failed call keeps the fused order.
    Eval 2026-11-05, answer judge (passage contains the expected answer), answer@1 fused -> reranked: independent set 60% -> 70%,
    held-out 73% -> 77%, tuned 67% -> 83%; answer@5 equal or +2. (The strict exact-sentence metric had shown a loss.)"""
    passages = "\n\n".join(f"[{i}] {h['header']}\n{h['text'][:600]}" for i, h in enumerate(hits))
    prompt = (f"Question d'une cellule anticipation feux de forêts : {query}\n\nPassages :\n{passages}\n\n"
              "Classe les numéros des passages du plus utile au moins utile pour répondre à la question. Réponds en JSON.")
    try:
        r = httpx.post(f"{OLLAMA}/api/chat", timeout=300, json={
            "model": model, "messages": [{"role": "user", "content": prompt}], "format": RERANK_SCHEMA, "stream": False,
            "think": False, "options": {"num_ctx": LLM_CTX, "temperature": 0, "num_predict": 80}}).json()
        order = [i for i in json.loads(r["message"]["content"])["order"] if isinstance(i, int) and 0 <= i < len(hits)]
    except (httpx.HTTPError, KeyError, json.JSONDecodeError):
        order = []
    order = list(dict.fromkeys(order)) + [i for i in range(len(hits)) if i not in order]
    return [hits[i] for i in order]


@lru_cache(maxsize=64)
def _sections(stem: str) -> dict[str, dict]:
    return {s["id"]: s for s in json.loads((pdf_pages.WORK / "sections" / f"{stem}.json").read_text(encoding="utf-8"))}


def parent_text(hit: dict, cap: int = 8000) -> str:
    """The whole section a chunk comes from (~2k tokens max): what the LLM reads."""
    if not hit.get("parent"):  # figure description
        return hit["text"]
    s = _sections(hit["doc"])[hit["parent"]]
    text = "\n\n".join(b["text"] for b in s["blocks"])
    if len(text) <= cap:
        return text
    i = max(0, text.find(hit["text"][:200]) - cap // 3)  # centre the cap on the matched chunk
    return text[i:i + cap]


_gpu = threading.Lock()  # one Ollama call chain at a time on a 6 GB GPU


def retrieve(query: str, k: int = 3, rerank_hits: bool = True, pool: int = 8) -> list[dict]:
    """Production search: fused top-`pool`, LLM-reranked, cut to k. Shared by the in-process retriever and the rag service."""
    with _gpu:
        hits = search(query, k=max(k, pool) if rerank_hits else k)
        if rerank_hits and len(hits) > 1:
            hits = rerank(query, hits)
    return hits[:k]
