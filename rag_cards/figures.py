"""Diagram pages of tier-1 documents -> one LLM description each (vision), stored as draft `figure` chunks."""
import base64
import json
from pathlib import Path

import httpx
import pymupdf

from . import pdf_pages
from .search import LLM_CTX, OLLAMA

MODEL = "qwen3.5:4b"
PROMPT = ("Cette page vient d'un document de doctrine française de lutte contre les feux de forêts ({title}, page {page}). "
          "Décris en un paragraphe de 3 à 5 phrases, en français, ce que le schéma ou la figure enseigne pour la conduite des opérations "
          "(manœuvre, positionnement des moyens, sécurité, organisation). Recopie les légendes utiles. "
          "Si la page n'est qu'une photo, une carte ou un logo sans enseignement opérationnel, réponds seulement : AUCUN.")


def describe(pdf: Path, stem: str, title: str, min_cov: float = 0.3) -> list[dict]:
    pages = pdf_pages.load(stem)["pages"]
    sections = json.loads((pdf_pages.WORK / "sections" / f"{stem}.json").read_text(encoding="utf-8"))
    out = []
    with pymupdf.open(pdf) as doc:
        for p in pages:
            if p["img_cov"] < min_cov or p["noise"] not in (None, "image_only"):
                continue
            png = doc[p["page"] - 1].get_pixmap(dpi=110).tobytes("png")
            r = httpx.post(f"{OLLAMA}/api/chat", timeout=600, json={
                "model": MODEL, "stream": False, "think": False, "options": {"num_ctx": LLM_CTX, "temperature": 0, "num_predict": 400},
                "messages": [{"role": "user", "content": PROMPT.format(title=title, page=p["page"]),
                              "images": [base64.b64encode(png).decode()]}]}).json()
            text = r["message"]["content"].strip()
            if text.upper().startswith("AUCUN") or len(text) < 80:
                continue
            sec = next((s for s in sections if p["page"] in s["pages"]), None) or min(
                sections, key=lambda s: abs(s["pages"][0] - p["page"]))
            out.append({"id": f"{sec['id']}_fig_p{p['page']}", "doc": stem, "type": "figure", "pages": [p["page"]],
                        "parent": None, "header": " > ".join([title, *sec["path"]]) + f" (p.{p['page']}, schéma)",
                        "text": text, "tags": sec["tags"], "cards": [], "status": "draft"})
    dest = pdf_pages.WORK / "chunks" / f"{stem}.figures.jsonl"
    dest.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in out), encoding="utf-8")
    return out
