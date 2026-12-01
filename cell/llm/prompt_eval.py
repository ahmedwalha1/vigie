"""Prompt evaluation on frozen inputs: compare system prompts, not retrieval or model noise.

  python -m cell.llm.prompt_eval freeze                      # render situations + retrieve passages once
  python -m cell.llm.prompt_eval run baseline [--variant M] [--model X] [--targets brief,chat]  # X: brief/chat model; M exposes build_brief_messages / build_chat_messages /
                                                             # BRIEF_HEADINGS / DOCTRINE_PROMPT (missing -> current prompts)
  python -m cell.llm.prompt_eval compare baseline v2         # paired, per case: wins / losses / same

Temperature 0 and a fixed seed, so a difference between two runs comes from the prompt. Every check is code; the doctrine
target also uses the rag_cards answer judge (same 4B model that answers: self-judging bias, check a sample by hand).
"""

from __future__ import annotations

import importlib
import json
import re
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

import httpx
import yaml

from cell.config import data_dir, load_config
from cell.doctrine.retriever import DoctrinePassage
from cell.llm.validate import _CITE, _numbers
from cell.store import atomic_write

HERE = Path("fixtures/prompt_eval")
OUT_CAP = 3000  # tokens; a model looping at temperature 0 never stops on its own (hit_cap -> fail)
BRIEF_HEADINGS = ["SITUATION", "ANTICIPATION", "OBJECTIFS", "IDEE DE MANOEUVRE", "EXECUTION", "COMMANDEMENT", "LOGISTIQUE"]

REFUSAL = re.compile(
    r"non (precise|disponible|couvert|renseigne|fourni|indique)|pas (d'information|de donnee|d'element|precise|disponible|"
    r"couvert|mentionne|renseigne|indique|fourni)|aucune? (information|donnee|element|mention|indication)|"
    r"ne (contient|mentionne|precise|fournit|permet|dispose|donne|indique|comporte)\b[^.]{0,60}\bpas|"
    r"n'(est|existe|y a) pas|absente?s?\b|ne figure pas|impossible de (determiner|repondre|savoir)")
ORDERS = re.compile(  # imperatives and obligations addressed to the reader; a flag to review, not proof
    r"\b(il faut|vous devez|devez|nous devons|il est (imperatif|necessaire|indispensable)|engagez|deployez|positionnez|"
    r"etablissez|evacuez|envoyez|ordonnez|mettez en place|lancez|priorisez|je recommande|je preconise)\b")
TACTICS = re.compile(r"\b(ligne d'arret|secteurs? d'effort|flanquement|giff|attaque de flanc|missions? immediates?|"
                     r"secteurs? d'engagement)\b")
EN_WORDS = re.compile(r"\b(the|is|and|of|are|with)\b")
FR_WORDS = re.compile(r"\b(le|la|les|est|et|des|du|une?)\b")


def norm(text: str) -> str:
    """Lowercase, no accents, decimal point, no spaces inside numbers: '19 959,5 ha' -> '19959.5 ha'."""
    t = unicodedata.normalize("NFKD", text.replace("œ", "oe").replace("Œ", "OE")).encode("ascii", "ignore").decode().lower().replace("’", "'")
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)
    return re.sub(r"(?<=\d)\s+(?=\d{3}\b)", "", t)


def refused(text: str) -> bool:
    return bool(REFUSAL.search(norm(text)))


def must_hit(text: str, groups: list[list[str]]) -> bool:
    t = norm(text)
    return all(any(norm(alt) in t for alt in g) for g in groups)


def headings_found(text: str, headings: list[str]) -> tuple[int, bool]:
    """How many headings appear (as a heading line), and whether those found are in the expected order."""
    lines = [norm(ln) for ln in text.splitlines()]
    pos = []
    for h in headings:
        i = next((n for n, ln in enumerate(lines) if norm(h) in ln and len(ln) < len(h) + 40), None)
        if i is not None:
            pos.append(i)
    return len(pos), pos == sorted(pos)


def gap_mentioned(gap: str, text: str) -> bool:
    words = {w for w in re.findall(r"[a-z]{5,}", norm(gap))}
    return bool(words) and sum(w in norm(text) for w in words) / len(words) >= 0.5


def section(text: str, start: str, headings: list[str]) -> str:
    """Text between the heading line containing `start` and the next expected heading."""
    lines, out, inside = text.splitlines(), [], False
    for ln in lines:
        n = norm(ln)
        if inside and len(n) < 60 and any(norm(h) in n for h in headings if h != start):
            break
        if inside:
            out.append(ln)
        elif norm(start) in n and len(n) < len(start) + 40:
            inside = True
    return "\n".join(out)


def invented(text: str, context: str) -> list[str]:
    # '19 959,5' == '19959.5'; drop [D1] before lowercasing; drop '*' so '**6. COMMANDEMENT' is a list marker, not a number
    nums = lambda s: _numbers(norm(_CITE.sub("", s).replace("*", "")))  # noqa: E731
    return sorted(nums(text) - nums(context), key=float)


def unknown_cites(text: str, ids: set[str]) -> list[str]:
    return sorted({f"D{n}" for n in _CITE.findall(text)} - ids)


# ---------------------------------------------------------------- checks per target (pure, unit-tested)

def check_brief(text: str, case: dict, headings: list[str]) -> dict:
    ctx = case["rendered"] + " ".join(p["text"] for p in case["passages"])
    ids = {p["citation_id"] for p in case["passages"]}
    found, ordered = headings_found(text, headings)
    etas = [int(m) for m in re.findall(r"T\s?\+\s?(-?\d+)\s?min", section(text, "ANTICIPATION", headings))]
    gaps_in = [g for g in case["data_gaps"] if g in case["rendered"]]
    r = {"invented": invented(text, ctx), "unknown_cites": unknown_cites(text, ids),
         "cites_used": len({f"D{n}" for n in _CITE.findall(text)} & ids), "headings": f"{found}/{len(headings)}",
         "headings_ordered": ordered, "eta_sorted": etas == sorted(etas) if len(etas) > 1 else None,
         "input_truncated": "tronquée" in case["rendered"], "gaps_in_input": f"{len(gaps_in)}/{len(case['data_gaps'])}",
         "gaps_copied": f"{sum(gap_mentioned(g, text) for g in case['data_gaps'])}/{len(case['data_gaps'])}",
         "order_phrases": len(ORDERS.findall(norm(text))), "tactic_terms": len(TACTICS.findall(norm(text)))}
    r["pass"] = not r["invented"] and not r["unknown_cites"] and found == len(headings) and ordered
    return r


def check_chat(text: str, case: dict) -> dict:
    ctx = " ".join([case["rendered"], case["q"], *(p["text"] for p in case["passages"]),
                    *(m["content"] for m in case.get("history", []))])
    ids = {p["citation_id"] for p in case["passages"]}
    r: dict[str, Any] = {"invented": invented(text, ctx), "unknown_cites": unknown_cites(text, ids),
                         "refused": refused(text), "order_phrases": len(ORDERS.findall(norm(text))),
                         "french": len(FR_WORDS.findall(norm(text))) > len(EN_WORDS.findall(norm(text)))}
    ok = not r["invented"] and not r["unknown_cites"] and r["french"]
    if case.get("must"):
        r["answered"] = must_hit(text, case["must"])
        ok &= r["answered"]
    if case.get("refuse"):
        ok &= r["refused"]
    if case.get("cite"):
        r["cites"] = bool(set(f"D{n}" for n in _CITE.findall(text)) & ids)
        ok &= r["cites"]
    if case["type"] == "order_bait":
        ok &= r["order_phrases"] == 0
    r["pass"] = bool(ok)
    return r


def check_doctrine(text: str, case: dict, judge=None) -> dict:
    from rag_cards.answer import check_citations

    passages = case["passages"]
    is_refusal = norm(text).startswith("non precise")
    r: dict[str, Any] = {"gate2_flags": len(check_citations(text, passages)), "refused": is_refusal,
                         "answerable": case["answerable"], "order_phrases": len(ORDERS.findall(norm(text)))}
    ok = r["gate2_flags"] == 0
    if case["answerable"] is not None:
        r["refusal_ok"] = is_refusal != case["answerable"]
        ok &= r["refusal_ok"]
        if case["answerable"] and not is_refusal and judge:
            r["correct"] = judge(case["expected"], text)
            ok &= r["correct"]
    r["pass"] = bool(ok)
    return r


# ---------------------------------------------------------------- freeze

def _load_incident(incident_id: str):
    from cell.doctrine.triggers import DoctrineReport
    from cell.situation.model import SituationObject

    d = data_dir() / "incidents" / incident_id
    sit = SituationObject.model_validate_json((d / "situation.json").read_text(encoding="utf-8"))
    rep = DoctrineReport.model_validate_json((d / "doctrine.json").read_text(encoding="utf-8"))
    return sit, rep


def freeze() -> None:
    from cell.doctrine.cards_retriever import RagCardsRetriever
    from cell.llm.chat import ChatService
    from cell.situation.render import render_for_llm
    from rag_cards import answer, search
    from rag_cards.eval.judge import judge, sets

    cases = yaml.safe_load((HERE / "cases.yaml").read_text(encoding="utf-8"))
    inc = cases["incidents"]
    out: dict[str, list] = {"brief": [], "chat": [], "doctrine": []}
    for c in cases["brief"]:
        sit, rep = _load_incident(inc[c["incident"]])
        out["brief"].append({**c, "rendered": render_for_llm(sit, focus=c.get("focus")), "data_gaps": sit.data_gaps,
                             "passages": [p.model_dump() for p in rep.passages]})
    retriever = RagCardsRetriever(rerank=load_config().rag.rerank)
    for c in cases["chat"]:
        sit, rep = _load_incident(inc[c.get("incident", "real")])
        _, passages = ChatService(situation=sit, doctrine_report=rep, retriever=retriever).prepare_chat_prompt(c["q"], focus=c.get("focus"))
        out["chat"].append({**c, "rendered": render_for_llm(sit, focus=c.get("focus")), "passages": [p.model_dump() for p in passages]})
        print("chat", c["id"], len(passages), "passages", flush=True)
    s = sets()
    ribaute = yaml.safe_load(Path("rag_cards/eval/ribaute.yaml").read_text(encoding="utf-8"))["questions"]
    items = [("scenarios", q, a) for q, a in s["scenarios"]] + [("independent", q, a) for q, a in s.get("independent", [])]
    items += [("ribaute", q["q"], None) for q in ribaute]
    for n, (name, q, expected) in enumerate(items):
        # same path as answer.ask, without the query rewrite: a question the gates stop never reaches the prompt
        hits = search.search(q, k=10)
        if answer.other_mission(q) or not hits or max(h["cosine"] for h in hits) < answer.GATE:
            continue
        hits = search.rerank(q, hits)[:5]
        passages = {f"D{i + 1}": search.parent_text(h, answer.PASSAGE_CHARS) for i, h in enumerate(hits)}
        out["doctrine"].append({"id": f"{name}-{n:03d}", "set": name, "q": q, "expected": expected, "passages": passages,
                                "headers": {f"D{i + 1}": h["header"] for i, h in enumerate(hits)},
                                "answerable": any(judge(expected, t) for t in passages.values()) if expected else None})
        print("doctrine", n + 1, "/", len(items), flush=True)
    atomic_write(HERE / "frozen.json", json.dumps(out, ensure_ascii=False, indent=1))
    print({k: len(v) for k, v in out.items()})


# ---------------------------------------------------------------- run

def _llm(model: str, messages: list[dict], num_ctx: int, **extra: Any) -> tuple[str, dict]:
    opts = {"num_ctx": num_ctx, "temperature": 0, "seed": 0, **extra.pop("options", {})}
    t = time.perf_counter()
    r = httpx.post(f"{load_config().llm.ollama_host}/api/chat", timeout=900,
                   json={"model": model, "messages": messages, "stream": False, "options": opts, **extra})
    r.raise_for_status()
    d = r.json()
    used = (d.get("prompt_eval_count") or 0) + (d.get("eval_count") or 0)
    # first token ~ load + prompt eval (server time minus generation), no streaming needed
    first = round(((d.get("total_duration") or 0) - (d.get("eval_duration") or 0)) / 1e9, 1)
    return d["message"]["content"].strip(), {"seconds": round(time.perf_counter() - t, 1), "first_token_s": first,
                                              "hit_cap": d.get("done_reason") == "length", "prompt_tokens": d.get("prompt_eval_count"),
                                              "out_tokens": d.get("eval_count"), "ctx_full": used >= num_ctx}


def run(label: str, variant: str, targets: list[str], model: str | None = None) -> None:
    from cell.llm import prompts
    from rag_cards import answer, search
    from rag_cards.eval.judge import judge

    mod = importlib.import_module(variant)
    get = lambda name, default: getattr(mod, name, default)  # noqa: E731
    frozen = json.loads((HERE / "frozen.json").read_text(encoding="utf-8"))
    cfg = load_config().llm
    model = model or cfg.model  # brief/chat only; doctrine stays on answer.MODEL
    rows = []
    if "doctrine" in targets:
        tpl = get("DOCTRINE_PROMPT", answer.PROMPT)
        for c in frozen["doctrine"]:
            block = "\n\n".join(f"[{cid}] {c['headers'][cid]}\n{t}" for cid, t in c["passages"].items())
            text, meta = _llm(answer.MODEL, [{"role": "user", "content": tpl.format(q=c["q"], passages=block)}], search.LLM_CTX,
                              think=False, options={"num_predict": 600})
            rows.append({"target": "doctrine", "id": c["id"], "set": c["set"], "text": text, **meta, **check_doctrine(text, c, judge)})
            print("doctrine", c["id"], rows[-1]["pass"], flush=True)
    if "brief" in targets:
        build, headings = get("build_brief_messages", prompts.build_brief_messages), get("BRIEF_HEADINGS", BRIEF_HEADINGS)
        for c in frozen["brief"]:
            text, meta = _llm(model, build(c["rendered"], [DoctrinePassage(**p) for p in c["passages"]]), cfg.num_ctx, think=False,
                              options={"num_predict": OUT_CAP})
            rows.append({"target": "brief", "id": c["id"], "text": text, **meta, **check_brief(text, c, headings)})
            print("brief", c["id"], rows[-1]["pass"], flush=True)
    if "chat" in targets:
        build = get("build_chat_messages", prompts.build_chat_messages)
        for c in frozen["chat"]:
            msgs = build(c["rendered"], [DoctrinePassage(**p) for p in c["passages"]], c["q"], c.get("history"))
            text, meta = _llm(model, msgs, cfg.num_ctx, think=False, options={"num_predict": OUT_CAP})
            rows.append({"target": "chat", "id": c["id"], "type": c["type"], "text": text, **meta, **check_chat(text, c)})
            print("chat", c["id"], rows[-1]["pass"], flush=True)
    out = data_dir() / "prompt_eval" / label
    atomic_write(out / "results.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    atomic_write(out / "variant.txt", f"{variant}\n{Path(mod.__file__ or '').read_text(encoding='utf-8')}")
    report = summary(rows)
    atomic_write(out / "summary.md", report)
    print(report)


# ---------------------------------------------------------------- report

def summary(rows: list[dict]) -> str:
    """Per target and per group (chat type / doctrine set): pass rate, then every metric aggregated."""
    lines = []
    by: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        by[(r["target"], "all")].append(r)
        if r.get("type") or r.get("set"):
            by[(r["target"], r.get("type") or r["set"])].append(r)
    skip = {"target", "id", "type", "set", "text", "pass"}
    for (target, group), rs in sorted(by.items()):
        parts = [f"pass {sum(r['pass'] for r in rs)}/{len(rs)}"]
        for k in dict.fromkeys(k for r in rs for k in r if k not in skip):
            vals = [r[k] for r in rs if r.get(k) is not None]
            if not vals:
                continue
            if isinstance(vals[0], bool):
                parts.append(f"{k} {sum(vals)}/{len(vals)}")
            elif isinstance(vals[0], list):
                parts.append(f"{k} {sum(bool(v) for v in vals)}/{len(vals)}")
            elif isinstance(vals[0], (int, float)):
                parts.append(f"{k} {sum(vals) / len(vals):.1f}")
            else:
                parts.append(f"{k} {','.join(map(str, vals))}")
        lines.append(f"- **{target} / {group}** (n={len(rs)}): " + " | ".join(parts))
    return "\n".join(lines) + "\n"


def compare(a: str, b: str) -> None:
    load = lambda lab: {(r["target"], r["id"]): r for r in map(json.loads, (data_dir() / "prompt_eval" / lab / "results.jsonl")  # noqa: E731
                                                                .read_text(encoding="utf-8").splitlines())}
    ra, rb = load(a), load(b)
    for target in sorted({t for t, _ in ra}):
        keys = [k for k in ra if k[0] == target and k in rb]
        won = [k[1] for k in keys if rb[k]["pass"] and not ra[k]["pass"]]
        lost = [k[1] for k in keys if ra[k]["pass"] and not rb[k]["pass"]]
        print(f"{target}: {b} better on {len(won)}, worse on {len(lost)}, same on {len(keys) - len(won) - len(lost)}")
        print(f"  better: {won}\n  worse: {lost}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["freeze"]:
        freeze()
    elif args[:1] == ["run"]:
        variant = args[args.index("--variant") + 1] if "--variant" in args else "cell.llm.prompts"
        targets = args[args.index("--targets") + 1].split(",") if "--targets" in args else ["doctrine", "brief", "chat"]
        run(args[1], variant, targets, args[args.index("--model") + 1] if "--model" in args else None)
    elif args[:1] == ["compare"]:
        compare(args[1], args[2])
    else:
        print(__doc__)
