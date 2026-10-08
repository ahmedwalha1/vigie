"""OpenAI-compatible LLM provider with streaming (T-27; FR-61, NFR-6)."""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx

from cell.llm.provider import LLMProvider


class OpenAICompatProvider(LLMProvider):
    """LLM provider connecting to OpenAI-compatible endpoints."""

    def __init__(
        self,
        api_base: str = "http://127.0.0.1:8000/v1",
        api_key: str | None = None,
        model: str = "qwen2.5:7b-instruct",
        timeout_s: float = 120.0,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key or os.environ.get("LLM_API_KEY") or "none"
        self.model = model
        self.timeout = timeout_s

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key and self.api_key != "none":
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def generate(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        url = f"{self.api_base}/chat/completions"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": False,
        }
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, json=payload, headers=self._headers())
            resp.raise_for_status()
            data = resp.json()
            choices = data.get("choices", [])
            if choices:
                return choices[0].get("message", {}).get("content", "")
            return ""

    def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Iterator[str]:
        url = f"{self.api_base}/chat/completions"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": True,
        }
        with httpx.Client(timeout=self.timeout) as client:
            with client.stream("POST", url, json=payload, headers=self._headers()) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        choices = chunk.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                    except json.JSONDecodeError:
                        continue

    async def stream_async(self, messages: list[dict[str, str]], **kwargs: Any) -> AsyncIterator[str]:
        url = f"{self.api_base}/chat/completions"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": True,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", url, json=payload, headers=self._headers()) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        choices = chunk.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                    except json.JSONDecodeError:
                        continue
