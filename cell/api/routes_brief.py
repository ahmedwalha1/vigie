"""Brief management, SSE streaming generation, export, and doctrine endpoints (T-32; FR-44..FR-48, FR-63)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import unicodedata
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Query, Response
from fastapi.responses import FileResponse, StreamingResponse

from cell.api.dependencies import IncidentId, app_state, resolve_incident_file
from cell.doctrine.retriever import DoctrinePassage, DoctrineUnavailable
from cell.doctrine.triggers import DoctrineReport, TriggerEngine
from cell.errors import api_error
from cell.export.docx import ReportContext, export_brief_docx
from cell.export.markdown import export_brief_markdown
from cell.export.report import build_report_context
from cell.llm.brief import (
    Brief,
    build_brief,
    create_edited_brief,
    list_briefs,
    save_new_version,
)
from cell.llm.prompts import build_brief_messages
from cell.llm.validate import check_output
from cell.situation.model import SituationObject
from cell.situation.render import render_for_llm

router = APIRouter(prefix="/incidents", tags=["briefs"])


@router.get("/{incident_id}/doctrine")
def get_doctrine_report(incident_id: IncidentId) -> dict[str, Any]:
    """Get triggered queries and passages from doctrine.json (05 §6)."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    doc_file = resolve_incident_file(inc_dir, "doctrine.json")
    if not doc_file.exists():
        # Fallback to empty report
        return DoctrineReport().model_dump()
    with open(doc_file, encoding="utf-8") as f:
        return json.load(f)


@router.get("/{incident_id}/cards")
def get_applicable_cards(incident_id: IncidentId) -> dict[str, Any]:
    """Doctrine cards that apply to the situation, matched by code in the doctrine engine (no LLM)."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    sit_file = resolve_incident_file(inc_dir, "situation.json")
    if not sit_file.exists():
        raise api_error(404, "not_built", "Situation non construite")
    cards = getattr(app_state.retriever, "cards", None)  # the legacy engine and the fake have no cards
    if cards is None:
        return {"cards": [], "markdown": ""}
    try:
        return cards(json.loads(sit_file.read_text(encoding="utf-8")))
    except DoctrineUnavailable as e:
        raise api_error(503, "doctrine_unavailable", f"Doctrine indisponible : {e}") from e


@router.get("/{incident_id}/briefs")
def list_incident_briefs(incident_id: IncidentId) -> list[dict[str, Any]]:
    """List all brief versions for incident (05 §6)."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    briefs_dir = inc_dir / "briefs"
    briefs = list_briefs(briefs_dir)
    return [b.model_dump() for b in briefs]


@router.get("/{incident_id}/briefs/{version}")
def get_brief_version(incident_id: IncidentId, version: int) -> dict[str, Any]:
    """Get a specific brief version."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    briefs_dir = inc_dir / "briefs"
    target = briefs_dir / f"{version}.json"
    if not target.exists():
        raise api_error(404, "not_found", "Version introuvable")
    with open(target, encoding="utf-8") as f:
        return json.load(f)


@router.put("/{incident_id}/briefs")
def update_brief_content(incident_id: IncidentId, payload: dict[str, str]) -> dict[str, Any]:
    """Create a new 'edited' version of the brief (FR-46)."""
    markdown = payload.get("markdown", "").strip()
    if not markdown:
        raise api_error(422, "invalid_payload", "Markdown requis")
    inc_dir = app_state.store.get_incident_dir(incident_id)
    briefs_dir = inc_dir / "briefs"
    edited = create_edited_brief(briefs_dir, markdown)
    return edited.model_dump()


@router.post("/{incident_id}/brief/generate")
async def generate_brief_sse(incident_id: IncidentId) -> StreamingResponse:
    """Generate brief via SSE streaming (05 §6, FR-44)."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    sit_file = resolve_incident_file(inc_dir, "situation.json")
    if not sit_file.exists():
        raise api_error(404, "not_built", "Situation non construite")

    sit = SituationObject.model_validate_json(sit_file.read_text(encoding="utf-8"))

    # Load or run doctrine triggers
    doctrine_error: str | None = None
    doc_file = resolve_incident_file(inc_dir, "doctrine.json")
    if doc_file.exists():
        doc_report = DoctrineReport.model_validate_json(doc_file.read_text(encoding="utf-8"))
    else:
        engine = TriggerEngine(retriever=app_state.retriever, config=app_state.config)
        try:
            # blocking GPU retrieval: off the event loop
            doc_report = await asyncio.to_thread(engine.run, sit)
            engine.save_report(doc_report, doc_file)
        except DoctrineUnavailable as e:
            # no doctrine.json is written, so the next generation retries retrieval
            logging.getLogger(__name__).warning("doctrine unavailable: %s", e)
            doc_report = DoctrineReport()
            doctrine_error = f"Doctrine indisponible, note générée sans extraits : {e}"

    rendered = render_for_llm(sit)
    messages = build_brief_messages(rendered, doc_report.passages)

    briefs_dir = inc_dir / "briefs"
    provider = app_state.llm_provider

    async def sse_event_generator() -> AsyncIterator[str]:
        # Progress event
        yield 'event: progress\ndata: {"step": "retrieval", "done": 1, "total": 1}\n\n'
        await asyncio.sleep(0.05)

        full_content: list[str] = []
        try:
            async for token in provider.stream_async(messages):
                full_content.append(token)
                chunk_data = json.dumps({"text": token})
                yield f"event: token\ndata: {chunk_data}\n\n"
        except Exception as e:
            err_data = json.dumps({"error": str(e)})
            yield f"event: error\ndata: {err_data}\n\n"
            return

        final_text = "".join(full_content)
        saved = save_new_version(briefs_dir, build_brief(final_text, sit, doc_report, rendered, app_state.config))

        warnings = check_output(
            final_text,
            rendered + " ".join(p.text for p in doc_report.passages),
            {p.citation_id for p in doc_report.passages},
        )
        if doctrine_error:
            warnings.insert(0, doctrine_error)
        done_data = json.dumps({"version": saved.version, "warnings": warnings})
        yield f"event: done\ndata: {done_data}\n\n"

    return StreamingResponse(sse_event_generator(), media_type="text/event-stream")


def _file_stem(name: str, version: int) -> str:
    """ASCII file name from the fire name, e.g. 'Feu de Rebaute (Aude)' -> 'Feu_de_Rebaute_Aude_note_v1'."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_name).strip("_") or "sinistre"
    return f"{slug}_note_v{version}"


def _report_context(incident_id: IncidentId, inc_dir: Any) -> ReportContext | None:
    """Map, weather and key figures for the Word report; None when the situation is not built."""
    sit_file = inc_dir / "situation.json"
    if not sit_file.exists():
        return None
    try:
        inc = app_state.store.get(incident_id)
        situation = json.loads(sit_file.read_text(encoding="utf-8"))
        findings = SituationObject.model_validate(situation).all_findings()
        cache_root = app_state.store.cache_root(inc)
        return build_report_context(
            name=inc.name, departement=str(inc.departement), t0=inc.t0, duration_min=inc.duration_min,
            inc_dir=inc_dir, cache_root=cache_root, situation=situation, findings=findings,
        )
    except Exception:  # noqa: BLE001 - never block the download: fall back to the plain note
        logging.getLogger(__name__).warning("report context failed", exc_info=True)
        return None


@router.get("/{incident_id}/briefs/{version}/export")
def export_brief(
    incident_id: IncidentId,
    version: int,
    format: str = Query("md"),
) -> Response:
    """Download brief as Markdown or Word (.docx) (05 §6, FR-47, FR-48)."""
    inc_dir = app_state.store.get_incident_dir(incident_id)
    briefs_dir = inc_dir / "briefs"
    target = briefs_dir / f"{version}.json"
    if not target.exists():
        raise api_error(404, "not_found", "Brief introuvable")

    brief = Brief.model_validate_json(target.read_text(encoding="utf-8"))

    # Passages
    doc_file = resolve_incident_file(inc_dir, "doctrine.json")
    passages: list[DoctrinePassage] = []
    if doc_file.exists():
        doc_report = DoctrineReport.model_validate_json(doc_file.read_text(encoding="utf-8"))
        passages = doc_report.passages

    export_dir = inc_dir / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)

    if format.lower() == "docx":
        docx_path = export_dir / f"brief_v{version}.docx"
        export_brief_docx(brief, passages, docx_path, _report_context(incident_id, inc_dir))
        return FileResponse(
            docx_path,
            filename=_file_stem(app_state.store.get(incident_id).name, version) + ".docx",
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    else:
        md_path = export_dir / f"brief_v{version}.md"
        export_brief_markdown(brief, passages, md_path)
        return FileResponse(
            md_path,
            filename=_file_stem(app_state.store.get(incident_id).name, version) + ".md",
            media_type="text/markdown; charset=utf-8",
        )
