"""FastAPI dependencies, state singletons, and validations (T-31)."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import Depends

from cell.config import AppConfig, load_config
from cell.doctrine.cards_retriever import RagCardsRetriever, RagHttpRetriever
from cell.doctrine.retriever import DisabledRetriever, DoctrineRetrieverProtocol
from cell.doctrine.triggers import DoctrineReport
from cell.errors import api_error
from cell.llm.provider import LLMProvider, get_llm_provider
from cell.situation.model import SituationObject
from cell.store import IncidentStore, InvalidIncidentIdError
from cell.store import validate_incident_id as validate_store_id


def validate_incident_id(incident_id: str) -> str:
    """Validate 32-hex incident ID strictly (FR-59, 05 §5)."""
    try:
        return validate_store_id(incident_id)
    except InvalidIncidentIdError:
        raise api_error(400, "invalid_id", f"Identifiant d'incident invalide : {incident_id}") from None


IncidentId = Annotated[str, Depends(validate_incident_id)]


def load_situation(incident_id: str) -> SituationObject:
    """The built situation; 404 `not_built` until the build has run."""
    sit_file = app_state.store.get_incident_dir(incident_id) / "situation.json"
    if not sit_file.exists():
        raise api_error(404, "not_built", "Situation non construite")
    return SituationObject.model_validate_json(sit_file.read_text(encoding="utf-8"))


def load_doctrine(incident_id: str) -> DoctrineReport | None:
    """The saved doctrine report, or None before the triggers have run."""
    doc_file = app_state.store.get_incident_dir(incident_id) / "doctrine.json"
    return DoctrineReport.model_validate_json(doc_file.read_text(encoding="utf-8")) if doc_file.exists() else None


def build_retriever(config: AppConfig) -> DoctrineRetrieverProtocol:
    """rag service over HTTP when `rag.url` is set (containers), else the in-process rag_cards index."""
    rag = config.rag
    if not rag.enabled:
        logging.getLogger(__name__).warning("RAG disabled: doctrine reported as unavailable")
        return DisabledRetriever()
    if rag.url:
        return RagHttpRetriever(rag.url, rerank=rag.rerank)
    return RagCardsRetriever(rerank=rag.rerank)


class AppState:
    """Application-level dependencies and singletons."""

    def __init__(self) -> None:
        self.config: AppConfig = load_config()
        self.store: IncidentStore = IncidentStore()
        self.retriever: DoctrineRetrieverProtocol = build_retriever(self.config)
        self.llm_provider: LLMProvider = get_llm_provider(self.config.llm)
        self.background_tasks: dict[str, Any] = {}


app_state = AppState()
