"""FastAPI dependencies, state singletons, and validations (T-31)."""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import Depends

from cell.config import AppConfig, load_config
from cell.doctrine.cards_retriever import RagCardsRetriever, RagHttpRetriever
from cell.doctrine.retriever import DisabledRetriever, DoctrineRetrieverProtocol
from cell.errors import api_error
from cell.llm.provider import LLMProvider, get_llm_provider
from cell.store import IncidentStore, InvalidIncidentIdError
from cell.store import validate_incident_id as validate_store_id


def validate_incident_id(incident_id: str) -> str:
    """Validate 32-hex incident ID strictly (FR-59, 05 §5)."""
    try:
        return validate_store_id(incident_id)
    except InvalidIncidentIdError:
        raise api_error(400, "invalid_id", f"Identifiant d'incident invalide : {incident_id}") from None


IncidentId = Annotated[str, Depends(validate_incident_id)]


def resolve_incident_file(inc_dir: Any, filename: str) -> Any:
    """Resolve file that could reside directly in inc_dir or in inc_dir/cache."""
    direct = inc_dir / filename
    if direct.exists():
        return direct
    cached = inc_dir / "cache" / filename
    if cached.exists():
        return cached
    return direct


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
