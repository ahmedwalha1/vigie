"""Chat backend with spatial focus handling, doctrine fusion, and history persistence (T-29; F-8, FR-50..FR-53)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from cell.doctrine.retriever import CitationRegistry, DoctrinePassage, DoctrineRetrieverProtocol
from cell.doctrine.triggers import DoctrineReport
from cell.llm.prompts import build_chat_messages
from cell.llm.provider import LLMProvider
from cell.situation.model import SituationObject
from cell.situation.render import render_for_llm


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
    ) -> tuple[list[dict[str, str]], list[DoctrinePassage]]:
        """Construct prompt messages incorporating focused rendition and pertinent doctrine."""
        # 1. Focused situation rendition
        rendered = render_for_llm(self.situation, focus=focus)

        # 2. Gather doctrine passages:
        # First, include passages retrieved for the specific question
        relevant_passages: dict[str, DoctrinePassage] = {}
        if self.retriever is not None:
            try:
                question_passages = self.retriever.retrieve(query=question, k=3)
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

        # Second, include passages attached to the situation doctrine report
        for p in self.doctrine_report.passages:
            if p.citation_id not in relevant_passages:
                relevant_passages[p.citation_id] = p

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

    def ask(
        self,
        question: str,
        focus: dict[str, Any] | None = None,
    ) -> tuple[ChatMessage, ChatMessage]:
        """Ask question and generate assistant response synchronously."""
        if self.provider is None:
            raise RuntimeError("LLMProvider is required for chat")

        messages, passages = self.prepare_chat_prompt(question, focus=focus)
        answer_text = self.provider.generate(messages)

        # Extract cited IDs
        cited_cids = sorted({f"D{c}" for c in re.findall(r"\[D(\d+)\]", answer_text)})

        user_msg = ChatMessage(
            role="user",
            text=question,
            focus=focus,
        )
        assistant_msg = ChatMessage(
            role="assistant",
            text=answer_text,
            focus=focus,
            citations=cited_cids,
        )

        self.history.append(user_msg)
        self.history.append(assistant_msg)
        if self.chat_path:
            save_chat_history(self.history, self.chat_path)

        return user_msg, assistant_msg

    def stream_answer(
        self,
        question: str,
        focus: dict[str, Any] | None = None,
    ) -> Iterator[str]:
        """Stream answer tokens synchronously."""
        if self.provider is None:
            raise RuntimeError("LLMProvider is required for chat streaming")

        messages, _ = self.prepare_chat_prompt(question, focus=focus)
        yield from self.provider.stream(messages)

    async def stream_answer_async(
        self,
        question: str,
        focus: dict[str, Any] | None = None,
    ) -> AsyncIterator[str]:
        """Stream answer tokens asynchronously for SSE."""
        if self.provider is None:
            raise RuntimeError("LLMProvider is required for chat streaming")

        # retrieval is blocking (GPU worker): keep it off the event loop
        messages, _ = await asyncio.to_thread(self.prepare_chat_prompt, question, focus)
        async for token in self.provider.stream_async(messages):
            yield token
