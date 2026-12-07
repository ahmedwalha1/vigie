"""Post-generation checks on LLM output: unknown citations and numbers absent from the context (FR-45, M-4).

Advisory only: warnings are shown to the analyst, the text is never altered.
"""

from __future__ import annotations

import re

_CITE = re.compile(r"\[D(\d+)\]")
_CITE_GROUP = re.compile(r"\[D\d+(?:\s*,\s*D\d+)+\]")  # the model often writes [D15, D16] for [D15][D16]
_LIST_MARKER = re.compile(r"^\s*(?:#+\s*)?\d+[.)]\s", re.MULTILINE)
_NUM = re.compile(r"\d+(?:[.,]\d+)?")
_THOUSANDS_SPACE = re.compile(r"(?<=\d)[   ](?=\d{3}\b)")  # French '19 959,5' is one number, not 19 and 959.5


def _numbers(text: str) -> set[str]:
    text = _CITE.sub("", text).replace("*", "")  # '**6. COMMANDEMENT' is a list marker, not the number 6
    text = _LIST_MARKER.sub("", _THOUSANDS_SPACE.sub("", text))
    return {f"{float(n.replace(',', '.')):g}" for n in _NUM.findall(text)}


def check_output(text: str, context: str, citation_ids: set[str]) -> list[str]:
    """French warnings for citations not provided and numbers not found in `context`."""
    warnings: list[str] = []
    text = _CITE_GROUP.sub(lambda m: "".join(f"[{d.strip()}]" for d in m.group(0)[1:-1].split(",")), text)
    unknown = sorted({f"D{n}" for n in _CITE.findall(text)} - citation_ids)
    if unknown:
        warnings.append(f"Citations absentes des extraits fournis : {', '.join(unknown)}")
    unseen = sorted(_numbers(text) - _numbers(context), key=float)
    if unseen:
        warnings.append(f"Chiffres absents du contexte (à vérifier) : {', '.join(unseen)}")
    return warnings
