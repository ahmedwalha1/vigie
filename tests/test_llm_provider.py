"""Tests for LLM provider interface and streaming (T-27; FR-61, NFR-6)."""

import pytest

from cell.config import LLMConfig
from cell.llm.ollama import OllamaProvider
from cell.llm.openai_compat import OpenAICompatProvider
from cell.llm.provider import FakeLLMProvider, get_llm_provider


def test_get_llm_provider_factory():
    cfg_fake = LLMConfig(provider="fake")
    provider = get_llm_provider(cfg_fake)
    assert isinstance(provider, FakeLLMProvider)

    cfg_ollama = LLMConfig(provider="ollama", ollama_host="http://127.0.0.1:11434")
    provider_ollama = get_llm_provider(cfg_ollama)
    assert isinstance(provider_ollama, OllamaProvider)

    # Output is capped and thinking is off, so a looping or thinking model cannot run away (data/prompt_eval)
    payload = provider_ollama._payload([], True, {})
    assert payload["think"] is False
    assert payload["options"] == {"num_ctx": cfg_ollama.num_ctx, "num_predict": cfg_ollama.num_predict}

    cfg_openai = LLMConfig(provider="openai_compatible", api_base="http://localhost:8000/v1")
    provider_openai = get_llm_provider(cfg_openai)
    assert isinstance(provider_openai, OpenAICompatProvider)


def test_fake_llm_generate():
    provider = FakeLLMProvider("Réponse tactique simulée")
    messages = [{"role": "user", "content": "Que faire à H+2 ?"}]
    out = provider.generate(messages)
    assert out == "Réponse tactique simulée"
    assert len(provider.calls) == 1
    assert provider.calls[0] == messages


def test_fake_llm_stream_sync():
    provider = FakeLLMProvider("Ordre de mission")
    tokens = list(provider.stream([{"role": "user", "content": "Test"}]))
    assert len(tokens) >= 2
    assert "".join(tokens) == "Ordre de mission"


@pytest.mark.anyio
async def test_fake_llm_stream_async():
    provider = FakeLLMProvider("Alerte immédiate")
    chunks = []
    async for tok in provider.stream_async([{"role": "user", "content": "Test"}]):
        chunks.append(tok)
    assert "".join(chunks) == "Alerte immédiate"
