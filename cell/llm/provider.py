"""LLM provider abstraction, streaming interface, and factory (T-27; F-10, FR-61, NFR-6)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Iterator
from typing import Any

from cell.config import LLMConfig, load_config


class LLMProvider(ABC):
    """Abstract interface for LLM completions and streaming."""

    @abstractmethod
    def generate(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        """Generate full completion synchronously."""
        ...

    @abstractmethod
    def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Iterator[str]:
        """Stream completion tokens synchronously."""
        ...

    @abstractmethod
    async def stream_async(self, messages: list[dict[str, str]], **kwargs: Any) -> AsyncIterator[str]:
        """Stream completion tokens asynchronously."""
        ...


class FakeLLMProvider(LLMProvider):
    """Deterministic mock provider for testing without GPU or network."""

    def __init__(self, canned_response: str = "Situation opérationnelle analysée. Mesures de sécurité prioritaires appliquées.") -> None:
        self.canned_response = canned_response
        self.calls: list[list[dict[str, str]]] = []

    def generate(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        self.calls.append(messages)
        return self.canned_response

    def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Iterator[str]:
        self.calls.append(messages)
        # Yield word by word
        words = self.canned_response.split(" ")
        for i, w in enumerate(words):
            yield w + (" " if i < len(words) - 1 else "")

    async def stream_async(self, messages: list[dict[str, str]], **kwargs: Any) -> AsyncIterator[str]:
        self.calls.append(messages)
        words = self.canned_response.split(" ")
        for i, w in enumerate(words):
            yield w + (" " if i < len(words) - 1 else "")


def get_llm_provider(config: LLMConfig | None = None) -> LLMProvider:
    """Instantiate configured LLM provider (ollama or openai_compatible) (FR-61)."""
    cfg = config or load_config().llm
    provider_type = (cfg.provider or "ollama").lower()

    if provider_type == "fake":
        return FakeLLMProvider()

    if provider_type == "ollama":
        from cell.llm.ollama import OllamaProvider

        return OllamaProvider(
            host=cfg.ollama_host,
            model=cfg.model,
            num_ctx=cfg.num_ctx,
            num_predict=cfg.num_predict,
        )

    if provider_type in ("openai", "openai_compatible", "openai_compat"):
        from cell.llm.openai_compat import OpenAICompatProvider

        return OpenAICompatProvider(
            api_base=cfg.api_base or "http://127.0.0.1:8000/v1",
            model=cfg.api_model or cfg.model,
        )

    # Default fallback
    from cell.llm.ollama import OllamaProvider

    return OllamaProvider(host=cfg.ollama_host, model=cfg.model, num_ctx=cfg.num_ctx, num_predict=cfg.num_predict)
