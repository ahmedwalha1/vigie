"""Rule-card schema. Conditions use doctrine terms (vocabulary.yaml), never app field names; adapter.py maps the two."""
from typing import Any, Literal

from pydantic import BaseModel, Field

Kind = Literal["rule", "threshold", "principle"]
LinkType = Literal["requires", "refines", "see_also", "conflicts_with", "supersedes"]


class Source(BaseModel):
    doc: str  # registry stem
    page: int  # 1-based PDF page index, not the printed number
    quote: str  # verbatim, at most two sentences
    section: str | None = None


class Condition(BaseModel):
    term: str  # a vocabulary.yaml term, e.g. relative_humidity_pct
    op: Literal[">", "<", ">=", "<=", "==", "any_in"]
    value: Any = None


class Same(BaseModel):
    each: list[Condition]  # all must hold in the same hour (or the same place)


class Link(BaseModel):
    to: str
    type: LinkType


class Card(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_]{3,60}$")
    status: Literal["draft", "reviewed"] = "draft"
    source: Source
    kind: Kind
    when: list[Condition | Same] = []  # empty: a principle, always shown when its tags match
    statement: str
    action: str
    caveats: str = ""
    needs_local_data: list[str] = []
    tags: dict[str, Any] = {}
    links: list[Link] = []

    def conditions(self) -> list[Condition]:
        return [c for w in self.when for c in (w.each if isinstance(w, Same) else [w])]
