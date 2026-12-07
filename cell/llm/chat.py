"""Chat backend with spatial focus handling, doctrine fusion, and history persistence (T-29; F-8, FR-50..FR-53)."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from cell.doctrine.cards_retriever import card_passages
from cell.doctrine.retriever import CitationRegistry, DoctrinePassage, DoctrineRetrieverProtocol
from cell.doctrine.triggers import DoctrineReport
from cell.llm.prompts import build_chat_messages
from cell.llm.provider import LLMProvider
from cell.situation.model import SituationObject
from cell.situation.render import render_for_llm

CHAT_PASSAGES = 5  # doctrine passages given to the chat per question
CHAT_CARDS = 3  # rules the data triggers, added to them


class ChatMessage(BaseModel):
    """Chat message schema stored in chat.json (05 §3, FR-52)."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    role: Literal["user", "assistant"]
    text: str
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    focus: dict[str, Any] | None = None
    citations: list[str] = Field(default_factory=list)
    finding_ids: list[str] = Field(default_factory=list)


def load_chat_history(chat_path: Path | str) -> list[ChatMessage]:
    """Load chat history from JSON file."""
    path = Path(chat_path)
    if not path.exists():
        return []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            return [ChatMessage.model_validate(m) for m in data]
        return []
    except Exception:
        return []


def save_chat_history(messages: list[ChatMessage], chat_path: Path | str) -> Path:
    """Save chat history to JSON file."""
    path = Path(chat_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = [m.model_dump() for m in messages]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(raw, f, indent=2, ensure_ascii=False)
    return path


class ChatService:
    """Manages tactical chat conversations with spatial focus (FR-50..FR-53)."""

    def __init__(
        self,
        situation: SituationObject,
        doctrine_report: DoctrineReport | None = None,
        retriever: DoctrineRetrieverProtocol | None = None,
        provider: LLMProvider | None = None,
        chat_path: Path | str | None = None,
        doctrine_path: Path | str | None = None,
    ) -> None:
        self.situation = situation
        self.doctrine_report = doctrine_report or DoctrineReport()
        self.retriever = retriever
        self.provider = provider
        self.chat_path = Path(chat_path) if chat_path else None
        self.doctrine_path = Path(doctrine_path) if doctrine_path else None
        # Question-time passages reuse the ids of doctrine.json so [D#] means one thing everywhere
        self._registry = CitationRegistry()
        self._registry.seed(self.doctrine_report.passages)
        self.history: list[ChatMessage] = load_chat_history(self.chat_path) if self.chat_path else []

    def prepare_chat_prompt(
        self,
        question: str,
        focus: dict[str, Any] | None = None,
        horizon_min: float | None = None,
    ) -> tuple[list[dict[str, str]], list[DoctrinePassage]]:
        """Construct prompt messages incorporating focused rendition and pertinent doctrine."""
        # 1. Focused situation rendition, cut at the analysis window
        rendered = render_for_llm(self.situation, focus=focus, horizon_min=horizon_min)

        # 2. Doctrine: only the passages that match the question. The whole doctrine.json (17 passages on Ribaute)
        # was 70% of the context and the model answered from it instead of from the fire.
        relevant_passages: dict[str, DoctrinePassage] = {}
        # Rules this fire's data triggers (matched by code, cut at the window) come first, then what the question retrieves
        saved = {p.citation_id for p in self.doctrine_report.passages}
        for p in card_passages(self.retriever, self.situation.model_dump(mode="json"), self._registry, horizon_min, cap=CHAT_CARDS):
            relevant_passages[p.citation_id] = p
            if p.citation_id not in saved:
                self.doctrine_report.passages.append(p)
                self._save_doctrine()
        if self.retriever is not None:
            try:
                question_passages = self.retriever.retrieve(query=question, k=CHAT_PASSAGES)
            except Exception:  # noqa: BLE001 - chat still works from the saved doctrine
                logging.getLogger(__name__).warning("question retrieval failed", exc_info=True)
                question_passages = []
            known = {p.citation_id for p in self.doctrine_report.passages}
            for p in question_passages:
                p.citation_id = self._registry.get_citation_id(p.source_file, p.title, p.section)
                relevant_passages[p.citation_id] = p
                if p.citation_id not in known:
                    self.doctrine_report.passages.append(p)
                    known.add(p.citation_id)
                    self._save_doctrine()

        # Retrieval down or empty: fall back to the first passages of the saved doctrine
        if not relevant_passages:
            relevant_passages = {p.citation_id: p for p in self.doctrine_report.passages[:CHAT_PASSAGES]}

        passages_list = list(relevant_passages.values())

        # 3. Build messages with history
        history_dicts = [
            {"role": m.role, "content": m.text} for m in self.history
        ]
        messages = build_chat_messages(
            situation_rendered=rendered,
            passages=passages_list,
            question=question,
            history=history_dicts,
        )

        return messages, passages_list

    def _save_doctrine(self) -> None:
        if self.doctrine_path is not None:
            self.doctrine_path.parent.mkdir(parents=True, exist_ok=True)
            self.doctrine_path.write_text(self.doctrine_report.model_dump_json(indent=2), encoding="utf-8")

    async def stream_answer_async(
        self,
        question: str,
        focus: dict[str, Any] | None = None,
        horizon_min: float | None = None,
    ) -> AsyncIterator[str]:
        """Stream answer tokens asynchronously for SSE."""
        if self.provider is None:
            raise RuntimeError("LLMProvider is required for chat streaming")

        # retrieval is blocking (GPU worker): keep it off the event loop
        messages, _ = await asyncio.to_thread(self.prepare_chat_prompt, question, focus, horizon_min)
        async for token in self.provider.stream_async(messages):
            yield token
