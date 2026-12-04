"""Tests for ChatService with spatial focus and history (T-29; FR-50..FR-53, AC F-8)."""

from pathlib import Path

import pytest

from cell.doctrine.retriever import DoctrinePassage
from cell.doctrine.triggers import DoctrineReport
from cell.llm.chat import ChatMessage, ChatService, load_chat_history, save_chat_history
from cell.llm.provider import FakeLLMProvider
from cell.situation.model import (
    AccessAnalysis,
    Finding,
    FuelAnalysis,
    GeometryRef,
    SituationObject,
    TerrainAnalysis,
    WaterAnalysis,
)
from tests.fakes import FakeRetriever


def _make_situation_with_distant_findings() -> SituationObject:
    # Finding 1 in Sector A (lon 2.5, lat 43.1)
    f1 = Finding(
        id="f1",
        kind="exposure",
        severity="critical",
        title="Camping menacé dans la vallée nord",
        eta_min=45.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.5, 43.1]),
        details={},
    )
    # Finding 2 in Sector B (lon 2.9, lat 43.6 - far away)
    f2 = Finding(
        id="f2",
        kind="road_cut",
        severity="high",
        title="Route coupée secteur sud",
        eta_min=60.0,
        geometry_ref=GeometryRef(type="point", coordinates=[2.9, 43.6]),
        details={},
    )

    return SituationObject(
        incident={"name": "Incendie Test", "departement": "11"},
        exposure=[f1],
        access=AccessAnalysis(roads_cut=[f2]),
        terrain=TerrainAnalysis(),
        fuel=FuelAnalysis(),
        water=WaterAnalysis(),
    )


def test_different_focus_yields_different_prompts():
    sit = _make_situation_with_distant_findings()
    retriever = FakeRetriever()
    provider = FakeLLMProvider("Réponse du modèle")

    service = ChatService(situation=sit, retriever=retriever, provider=provider)

    question = "Quel est le risque principal dans cette zone ?"

    # Focus 1: around Sector A
    focus_a = {"type": "point", "coordinates": [2.5, 43.1], "radius_m": 2000.0}
    messages_a, _ = service.prepare_chat_prompt(question, focus=focus_a)
    prompt_text_a = "".join(m["content"] for m in messages_a)

    # Focus 2: around Sector B
    focus_b = {"type": "point", "coordinates": [2.9, 43.6], "radius_m": 2000.0}
    messages_b, _ = service.prepare_chat_prompt(question, focus=focus_b)
    prompt_text_b = "".join(m["content"] for m in messages_b)

    # They must be different!
    assert prompt_text_a != prompt_text_b

    # Prompt A must include Camping but exclude Route coupée secteur sud
    assert "Camping menacé dans la vallée nord" in prompt_text_a
    assert "Route coupée secteur sud" not in prompt_text_a

    # Prompt B must include Route coupée secteur sud but exclude Camping
    assert "Route coupée secteur sud" in prompt_text_b
    assert "Camping menacé dans la vallée nord" not in prompt_text_b


@pytest.mark.anyio
async def test_chat_stream_and_history_persistence(tmp_path: Path):
    sit = _make_situation_with_distant_findings()
    p1 = DoctrinePassage(
        citation_id="D1",
        text="Doctrine talweg",
        source_file="GDO.pdf",
        title="Talweg",
        section="Sécurité",
    )
    doc_report = DoctrineReport(passages=[p1])
    provider = FakeLLMProvider("Il convient d'engager un repli préventif [D1].")

    chat_file = tmp_path / "chat.json"
    service = ChatService(
        situation=sit,
        doctrine_report=doc_report,
        provider=provider,
        chat_path=chat_file,
    )

    answer = "".join([tok async for tok in service.stream_answer_async("Quelle est la consigne ?")])
    assert answer == "Il convient d'engager un repli préventif [D1]."
    assert "Doctrine talweg" in "".join(m["content"] for m in provider.calls[0])

    # The SSE route appends both messages and saves them
    service.history.extend([ChatMessage(role="user", text="Quelle est la consigne ?"),
                            ChatMessage(role="assistant", text=answer, citations=["D1"])])
    save_chat_history(service.history, chat_file)
    assert chat_file.exists()
    loaded = load_chat_history(chat_file)
    assert len(loaded) == 2
    assert loaded[1].text == "Il convient d'engager un repli préventif [D1]."


def test_question_passages_reuse_saved_citation_ids(tmp_path):
    saved = DoctrinePassage(citation_id="D7", text="x", source_file="GDO_FDF_2020.pdf",
                            title="Aérologie", section="Bascule de vent")
    report = DoctrineReport(passages=[saved])
    doc_path = tmp_path / "doctrine.json"
    service = ChatService(situation=_make_situation_with_distant_findings(), doctrine_report=report,
                          retriever=FakeRetriever(), provider=FakeLLMProvider(), doctrine_path=doc_path)

    _, passages = service.prepare_chat_prompt("bascule de vent ?")
    assert [p.citation_id for p in passages] == ["D7"]  # same section -> same id, nothing new saved
    assert not doc_path.exists()

    _, passages = service.prepare_chat_prompt("evacuation des ERP")
    new = next(p for p in passages if p.section == "Évacuation des ERP")
    assert new.citation_id == "D8"
    assert "D8" in doc_path.read_text(encoding="utf-8")


def test_chat_context_holds_only_question_doctrine_and_ends_with_the_fire():
    """The chat answered from 17 saved passages instead of the fire: only the question's passages go in,
    and the fire's situation comes last, right before the question."""
    saved = [DoctrinePassage(citation_id=f"D{i}", text=f"règle {i}", source_file="a.pdf", title="t", section=f"s{i}")
             for i in range(1, 18)]
    service = ChatService(situation=_make_situation_with_distant_findings(), doctrine_report=DoctrineReport(passages=saved),
                          retriever=FakeRetriever(), provider=FakeLLMProvider())
    messages, passages = service.prepare_chat_prompt("bascule de vent ?")
    assert 0 < len(passages) <= 5 and "règle 17" not in messages[1]["content"]
    ctx = messages[1]["content"]
    assert ctx.index("DOCTRINE") < ctx.index("SITUATION DE CE FEU")
