"""FastAPI application entrypoint for Wildfire Planning Cell Assistant (T-31, T-32; F-10, NFR-11)."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from cell.api.routes_brief import router as brief_router
from cell.api.routes_chat import router as chat_router
from cell.api.routes_incidents import router as incidents_router
from cell.api.routes_system import router as system_router

app = FastAPI(
    title="Wildfire Planning Cell Assistant API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware (frontend dev server on 5173, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Format HTTP errors as {'error': {'code': ..., 'message': ...}} (05 §6)."""
    detail = exc.detail
    if isinstance(detail, dict) and "error" in detail:
        return JSONResponse(status_code=exc.status_code, content=detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": "http_error", "message": str(detail)}},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Format validation errors."""
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error", "message": str(exc.errors())}},
    )


# Mount routers
app.include_router(system_router)
app.include_router(incidents_router)
app.include_router(brief_router)
app.include_router(chat_router)
