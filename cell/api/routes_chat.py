"""Chat SSE streaming and history management endpoints (T-32; FR-50..FR-53)."""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from cell.api.dependencies import IncidentId, app_state, load_doctrine, load_situation
from cell.doctrine.triggers import DoctrineReport
from cell.errors import api_error
from cell.llm.chat import ChatMessage, ChatService, load_chat_history, save_chat_history
from cell.llm.validate import check_output
from cell.situation.render import render_for_llm

router = APIRouter(prefix="/incidents", tags=["chat"])


@router.get("/{incident_id}/chat")
def get_chat_history(incident_id: IncidentId) -> list[dict[str, Any]]:
    """Get chat message history for incident (05 §6, FR-52)."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    chat_path = inc_dir / "chat.json"
    messages = load_chat_history(chat_path)
    return [m.model_dump() for m in messages]


@router.delete("/{incident_id}/chat")
def clear_chat_history(incident_id: IncidentId) -> dict[str, str]:
    """Clear chat history (05 §6)."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    chat_path = inc_dir / "chat.json"
    if chat_path.exists():
        chat_path.unlink()
    return {"status": "cleared"}


@router.post("/{incident_id}/chat")
async def chat_sse_endpoint(
    incident_id: IncidentId,
    payload: dict[str, Any],
) -> StreamingResponse:
    """Chat Q&A streaming answer via SSE with spatial focus (05 §6, FR-50..FR-53)."""
    question = payload.get("question", "").strip()
    if not question:
        raise api_error(422, "invalid_payload", "Question requise")

    focus = payload.get("focus")
    horizon = payload.get("horizon_min")  # analysis window chosen in the UI; None = whole simulation
    horizon_min = float(horizon) if isinstance(horizon, int | float) and horizon > 0 else None

    sit = load_situation(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)
    chat_path = inc_dir / "chat.json"
    service = ChatService(
        situation=sit,
        doctrine_report=load_doctrine(incident_id) or DoctrineReport(),
        retriever=app_state.retriever,
        provider=app_state.llm_provider,
        chat_path=chat_path,
        doctrine_path=inc_dir / "doctrine.json",
    )

    user_msg = ChatMessage(role="user", text=question, focus=focus)

    async def chat_sse_generator() -> AsyncIterator[str]:
        tokens: list[str] = []
        try:
            async for tok in service.stream_answer_async(question, focus=focus, horizon_min=horizon_min):
                tokens.append(tok)
                data = json.dumps({"token": tok})
                yield f"event: token\ndata: {data}\n\n"
        except Exception as e:
            service.history.append(user_msg)
            save_chat_history(service.history, chat_path)
            err_data = json.dumps({"error": str(e)})
            yield f"event: error\ndata: {err_data}\n\n"
            return

        final_text = "".join(tokens)
        cited_cids = sorted({f"D{c}" for c in re.findall(r"\[D(\d+)\]", final_text)})

        asst_msg = ChatMessage(
            role="assistant",
            text=final_text,
            focus=focus,
            citations=cited_cids,
        )
        service.history.extend([user_msg, asst_msg])
        save_chat_history(service.history, chat_path)

        passages = service.doctrine_report.passages
        done_data = json.dumps({
            "id": asst_msg.id,
            "citations": cited_cids,
            "warnings": check_output(
                final_text,
                render_for_llm(sit, focus=focus, horizon_min=horizon_min) + " ".join(p.text for p in passages),
                {p.citation_id for p in passages},
            ),
        })
        yield f"event: done\ndata: {done_data}\n\n"

    return StreamingResponse(chat_sse_generator(), media_type="text/event-stream")
