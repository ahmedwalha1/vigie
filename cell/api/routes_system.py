"""System health and configuration API endpoints (T-31)."""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, Depends

from cell.api.dependencies import app_state
from cell.auth import require_user
from cell.config import compute_config_hash
from cell.doctrine.retriever import DisabledRetriever

router = APIRouter(tags=["system"])


@router.get("/health")
def health_check() -> dict[str, Any]:
    """Health check: RAG engine, Ollama status, caches per département (05 §6)."""
    cfg = app_state.config
    ollama_ok = False
    try:
        with httpx.Client(timeout=2.0) as client:
            resp = client.get(f"{cfg.llm.ollama_host}/api/version")
            ollama_ok = (resp.status_code == 200)
    except Exception:
        ollama_ok = False

    # Check cached départements
    cache_root = app_state.store.root / "cache"
    cached_depts = []
    if cache_root.exists():
        for d in cache_root.iterdir():
            if (d / "manifest.json").exists():  # prepared départements, Corsica (2A, 2B) included
                cached_depts.append(d.name)

    return {
        "status": "ok",
        "rag_loaded": not isinstance(app_state.retriever, DisabledRetriever),
        "rag_last_error": getattr(app_state.retriever, "last_error", None),
        "ollama_reachable": ollama_ok,
        "cached_departements": sorted(cached_depts),
        "data_dir": str(app_state.store.base_dir),
    }


@router.get("/config", dependencies=[Depends(require_user)])
def get_effective_config() -> dict[str, Any]:
    """Get effective configuration and deterministic config hash (05 §6, F-10)."""
    cfg = app_state.config
    config_dict = cfg.model_dump(mode="json")
    cfg_hash = compute_config_hash(cfg)
    return {
        "config": config_dict,
        "hash": cfg_hash,
    }
