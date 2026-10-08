"""Brief generator, versioning, and persistence (T-28; F-7, FR-44..FR-47)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from cell.config import AppConfig, load_config
from cell.doctrine.triggers import DoctrineReport
from cell.llm.prompts import build_brief_messages
from cell.llm.provider import LLMProvider, get_llm_provider
from cell.situation.model import SituationObject
from cell.situation.render import render_for_llm


class Brief(BaseModel):
    """Operational brief representation with metadata (05 §3, FR-46)."""

    version: int = 1
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    source: Literal["generated", "edited"] = "generated"
    markdown: str
    model: str = "qwen2.5:7b-instruct"
    provider: str = "ollama"
    situation_hash: str = ""
    doctrine_hash: str = ""
    outdated: bool = False
    rendition_tokens: int = 0


def hash_string(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def compute_situation_hash(situation: SituationObject) -> str:
    raw = json.dumps(situation.model_dump(), sort_keys=True, default=str)
    return hash_string(raw)


def compute_doctrine_hash(report: DoctrineReport) -> str:
    raw = json.dumps(report.model_dump(), sort_keys=True, default=str)
    return hash_string(raw)


def generate_brief(
    situation: SituationObject,
    doctrine_report: DoctrineReport,
    provider: LLMProvider | None = None,
    config: AppConfig | None = None,
) -> Brief:
    """Generate a new operational SAOIECL brief."""
    cfg = config or load_config()
    llm = provider or get_llm_provider(cfg.llm)

    rendered = render_for_llm(situation)
    rendition_tokens = len(rendered) // 4  # approx tokens

    messages = build_brief_messages(rendered, doctrine_report.passages)
    content = llm.generate(messages)

    sit_hash = compute_situation_hash(situation)
    doc_hash = compute_doctrine_hash(doctrine_report)

    return Brief(
        version=1,
        source="generated",
        markdown=content,
        model=cfg.llm.model,
        provider=cfg.llm.provider,
        situation_hash=sit_hash,
        doctrine_hash=doc_hash,
        outdated=False,
        rendition_tokens=rendition_tokens,
    )


def save_brief(brief: Brief, briefs_dir: Path | str) -> Path:
    """Save brief to briefs/<n>.json (FR-46)."""
    target_dir = Path(briefs_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    file_path = target_dir / f"{brief.version}.json"
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(brief.model_dump(), f, indent=2, ensure_ascii=False)
    return file_path


def list_briefs(briefs_dir: Path | str) -> list[Brief]:
    """List all briefs in directory ordered by version."""
    target_dir = Path(briefs_dir)
    if not target_dir.exists():
        return []

    briefs: list[Brief] = []
    for p in sorted(target_dir.glob("*.json"), key=lambda f: int(f.stem) if f.stem.isdigit() else 0):
        try:
            with open(p, encoding="utf-8") as f:
                data = json.load(f)
            briefs.append(Brief.model_validate(data))
        except Exception:
            continue
    return briefs


def get_latest_brief(briefs_dir: Path | str) -> Brief | None:
    """Get the latest brief version."""
    all_b = list_briefs(briefs_dir)
    return all_b[-1] if all_b else None


def save_new_version(briefs_dir: Path | str, brief: Brief) -> Brief:
    """Save brief with next auto-incremented version number."""
    target_dir = Path(briefs_dir)
    existing = list_briefs(target_dir)
    next_ver = (existing[-1].version + 1) if existing else 1
    brief.version = next_ver
    save_brief(brief, target_dir)
    return brief


def create_edited_brief(briefs_dir: Path | str, markdown: str) -> Brief:
    """Create a new 'edited' version from existing brief (FR-46)."""
    target_dir = Path(briefs_dir)
    latest = get_latest_brief(target_dir)
    new_version = (latest.version + 1) if latest else 1

    edited = Brief(
        version=new_version,
        created_at=datetime.now(UTC).isoformat(),
        source="edited",
        markdown=markdown,
        model=latest.model if latest else "user_edited",
        provider=latest.provider if latest else "user_edited",
        situation_hash=latest.situation_hash if latest else "",
        doctrine_hash=latest.doctrine_hash if latest else "",
        outdated=False,
        rendition_tokens=latest.rendition_tokens if latest else 0,
    )
    save_brief(edited, target_dir)
    return edited
