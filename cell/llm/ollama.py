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
        model: str = "gemma4:e4b",
        timeout_s: float = 120.0,
        num_ctx: int | None = None,
        num_predict: int | None = None,
    ) -> None:
        self.host = host.rstrip("/")
        self.model = model
        self.timeout = timeout_s
        self.num_ctx = num_ctx
        self.num_predict = num_predict

    def _payload(self, messages: list[dict[str, str]], stream: bool, kwargs: dict[str, Any]) -> dict[str, Any]:
        opts = {k: v for k, v in {"num_ctx": self.num_ctx, "num_predict": self.num_predict}.items() if v}
        return {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": stream,
            "think": False,  # thinking models (gemma4, qwen3.5) would spend the output budget reasoning
            "options": {**opts, **kwargs.get("options", {})},
        }

    def generate(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        """Synchronous completion."""
        url = f"{self.host}/api/chat"
        payload = self._payload(messages, False, kwargs)
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("message", {}).get("content", "")

    def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Iterator[str]:
        """Synchronous token streaming."""
        url = f"{self.host}/api/chat"
        payload = self._payload(messages, True, kwargs)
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
        payload = self._payload(messages, True, kwargs)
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
