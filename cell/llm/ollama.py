"""Ollama LLM provider with streaming (T-27; FR-61, NFR-6)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx

from cell.llm.provider import LLMProvider


class OllamaProvider(LLMProvider):
    """LLM provider connecting to local Ollama instance."""

    def __init__(
        self,
        host: str = "http://127.0.0.1:11434",
        model: str = "qwen2.5:7b-instruct",
        timeout_s: float = 120.0,
        num_ctx: int | None = None,
    ) -> None:
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout_s
        self.num_ctx = num_ctx

    def _options(self, kwargs: dict[str, Any]) -> dict[str, Any]:
        opts = {"num_ctx": self.num_ctx} if self.num_ctx else {}
        return {**opts, **kwargs.get("options", {})}

    def generate(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        """Synchronous completion."""
        url = f"{self.host}/api/chat"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": False,
            "options": self._options(kwargs),
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("message", {}).get("content", "")

    def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Iterator[str]:
        """Synchronous token streaming."""
        url = f"{self.host}/api/chat"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": True,
            "options": self._options(kwargs),
        }
        with httpx.Client(timeout=self.timeout) as client:
            with client.stream("POST", url, json=payload) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                        content = chunk.get("message", {}).get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue

    async def stream_async(self, messages: list[dict[str, str]], **kwargs: Any) -> AsyncIterator[str]:
        """Asynchronous token streaming for SSE endpoints."""
        url = f"{self.host}/api/chat"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": True,
            "options": self._options(kwargs),
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", url, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                        content = chunk.get("message", {}).get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue
