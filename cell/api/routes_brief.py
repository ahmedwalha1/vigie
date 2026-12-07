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

from cell.api.dependencies import IncidentId, app_state, load_doctrine, load_situation
from cell.doctrine.cards_retriever import CARD_RULE, card_passages
from cell.doctrine.retriever import CitationRegistry, DoctrineUnavailable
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
    """Get triggered queries and passages from doctrine.json (05 §6); empty before the triggers have run."""
    return (load_doctrine(incident_id) or DoctrineReport()).model_dump(mode="json")


@router.get("/{incident_id}/cards")
def get_applicable_cards(incident_id: IncidentId) -> dict[str, Any]:
    """Doctrine cards that apply to the situation, matched by code in the doctrine engine (no LLM)."""
    sit = load_situation(incident_id)
    cards = getattr(app_state.retriever, "cards", None)  # the disabled retriever and the test fake have no cards
    if cards is None:
        return {"cards": [], "markdown": ""}
    try:
        return cards(sit.model_dump(mode="json"))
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
async def generate_brief_sse(incident_id: IncidentId, horizon_min: float | None = Query(None, gt=0)) -> StreamingResponse:
    """Generate brief via SSE streaming (05 §6, FR-44); `horizon_min` limits it to the analysis window chosen in the UI."""
    sit = load_situation(incident_id)
    inc_dir = app_state.store.get_incident_dir(incident_id)

    # Load or run doctrine triggers
    doctrine_error: str | None = None
    doc_report = load_doctrine(incident_id)
    if doc_report is None:
        engine = TriggerEngine(retriever=app_state.retriever, config=app_state.config)
        try:
            # blocking GPU retrieval: off the event loop
            doc_report = await asyncio.to_thread(engine.run, sit)
            engine.save_report(doc_report, inc_dir / "doctrine.json")
        except DoctrineUnavailable as e:
            # no doctrine.json is written, so the next generation retries retrieval
            logging.getLogger(__name__).warning("doctrine unavailable: %s", e)
            doc_report = DoctrineReport()
            doctrine_error = f"Doctrine indisponible, note générée sans extraits : {e}"

    # Cards the data triggers, cut at the analysis window: new [D#] ids, saved with the doctrine so exports can resolve them
    registry = CitationRegistry()
    registry.seed(doc_report.passages)
    cards = await asyncio.to_thread(card_passages, app_state.retriever, sit.model_dump(mode="json"), registry, horizon_min)
    searched = [p for p in doc_report.passages if not (p.rule_id or "").startswith(CARD_RULE)]  # cards of an earlier window stay out
    known = {p.citation_id for p in doc_report.passages}
    doc_report.passages += [p for p in cards if p.citation_id not in known]
    if cards and doctrine_error is None:
        (inc_dir / "doctrine.json").write_text(doc_report.model_dump_json(indent=2), encoding="utf-8")
    prompt_passages = searched + cards

    rendered = render_for_llm(sit, horizon_min=horizon_min)
    messages = build_brief_messages(rendered, prompt_passages)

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
        saved = save_new_version(briefs_dir, build_brief(final_text, sit, doc_report, rendered, app_state.config, horizon_min=horizon_min))

        warnings = check_output(
            final_text,
            rendered + " ".join(p.text + " " + (p.query if p.rule_id and p.rule_id.startswith(CARD_RULE) else "") for p in prompt_passages),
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

    doc_report = load_doctrine(incident_id)
    passages = doc_report.passages if doc_report else []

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
