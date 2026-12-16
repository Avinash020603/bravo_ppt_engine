"""Versioned REST API. Request bodies are never logged or persisted."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.background import BackgroundTask

from app import SUPPORTED_SCHEMA_MAJOR, SUPPORTED_SCHEMA_VERSION, __version__
from app.api.security import require_api_key
from app.core.config import get_settings
from app.core.errors import Issue
from app.planning.planner import plan_deck, profile_slide_names
from app.presentation.theme import THEMES
from app.schemas.response import (
    CapabilitiesResponse, HealthResponse, IssueOut, SlideProfileOut, ValidationResponse,
)
from app.services.file_output import PPTX_MEDIA_TYPE, write_temp_deck
from app.services.validation import ValidationResult, validate_payload

log = logging.getLogger("bravo_ppt_engine.api")

public = APIRouter()
api = APIRouter(prefix="/api/v1", dependencies=[Depends(require_api_key)])

PAYLOAD_DOC = {"requestBody": {"required": True, "content": {"application/json": {
    "schema": {"$ref": "#/components/schemas/PresentationRequest"}}}}}


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not allowed in payloads")


async def _read_json(request: Request) -> tuple[Any, list[Issue]]:
    raw = await request.body()
    if not raw:
        return None, [Issue("$", "request body is empty", "empty_body")]
    try:
        # parse_constant rejects the non-standard NaN / Infinity / -Infinity literals.
        return json.loads(raw, parse_constant=_reject_constant), []
    except (ValueError, UnicodeDecodeError) as exc:
        return None, [Issue("$", f"invalid JSON: {exc}", "invalid_json")]


def _response(result: ValidationResult, raw: Any) -> ValidationResponse:
    p = result.payload
    return ValidationResponse(
        valid=result.valid,
        schema_version=p.schema_version if p else (raw.get("schema_version") if isinstance(raw, dict) else None),
        audience=p.presentation.audience if p else None,
        errors=[IssueOut(**e.as_dict()) for e in result.errors],
        warnings=[IssueOut(**w.as_dict()) for w in result.warnings],
        planned_slides=plan_deck(p).titles if p else [],
    )


@public.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    s = get_settings()
    return HealthResponse(status="ok", engine_version=__version__, environment=s.env,
                          auth_configured=s.auth_configured)


@api.get("/capabilities", response_model=CapabilitiesResponse, tags=["system"])
def capabilities() -> CapabilitiesResponse:
    return CapabilitiesResponse(
        engine_version=__version__,
        schema_version=SUPPORTED_SCHEMA_VERSION,
        supported_schema_major=SUPPORTED_SCHEMA_MAJOR,
        audiences=["cxo", "domain_head"],
        themes=sorted(THEMES),
        slide_profiles=[
            SlideProfileOut(audience=a, slide_counts=[8, 9, 10], default_slide_count=9, slides=profile_slide_names(a))
            for a in ("cxo", "domain_head")
        ],
        output_formats=["pptx"],
        external_network_calls=False,
    )


@api.post("/presentations/validate", response_model=ValidationResponse, tags=["presentations"],
          openapi_extra=PAYLOAD_DOC, responses={422: {"model": ValidationResponse}})
async def validate(request: Request):
    raw, issues = await _read_json(request)
    result = ValidationResult(None, issues) if issues else validate_payload(raw)
    body = _response(result, raw)
    return JSONResponse(body.model_dump(), status_code=200 if result.valid else 422)


@api.post("/presentations/generate", tags=["presentations"], openapi_extra=PAYLOAD_DOC,
          responses={200: {"content": {PPTX_MEDIA_TYPE: {}}, "description": "Generated deck"},
                     422: {"model": ValidationResponse}})
async def generate(request: Request):
    raw, issues = await _read_json(request)
    result = ValidationResult(None, issues) if issues else validate_payload(raw)
    if not result.valid:
        return JSONResponse(_response(result, raw).model_dump(), status_code=422)
    started = time.perf_counter()
    deck = await run_in_threadpool(write_temp_deck, result.payload)
    log.info("generated deck audience=%s slides=%d in %.0f ms", result.payload.presentation.audience,
             len(plan_deck(result.payload).slides), (time.perf_counter() - started) * 1000)
    return FileResponse(
        deck.path, media_type=PPTX_MEDIA_TYPE, filename=deck.filename,
        background=BackgroundTask(deck.cleanup),
        headers={"X-Engine-Warnings": str(len(result.warnings)), "Cache-Control": "no-store"},
    )


# ---------- Executive Pack deck (the Claude Slides design; pack schema 1.x) ----------
@api.post("/decks/executive-pack", tags=["presentations"],
          responses={200: {"content": {PPTX_MEDIA_TYPE: {}}, "description": "Executive Pack deck"}})
async def executive_pack_deck(request: Request):
    from pydantic import ValidationError

    from app.pack import render as pack_render
    from app.pack.schema import PackDeck

    raw, issues = await _read_json(request)
    if issues:
        return JSONResponse({"valid": False, "errors": [i.as_dict() for i in issues]}, status_code=422)
    try:
        deck = PackDeck.model_validate(raw)
    except ValidationError as exc:
        errors = [{"path": ".".join(str(p) for p in e["loc"]), "message": e["msg"], "code": e["type"]}
                  for e in exc.errors()]
        return JSONResponse({"valid": False, "errors": errors[:50]}, status_code=422)
    started = time.perf_counter()
    data = await run_in_threadpool(pack_render.pptx_bytes, deck)
    log.info("generated executive pack deck audience=%s in %.0f ms", deck.meta.audience,
             (time.perf_counter() - started) * 1000)
    return Response(content=data, media_type=PPTX_MEDIA_TYPE, headers={
        "Content-Disposition": f'attachment; filename="{pack_render.filename(deck)}"', "Cache-Control": "no-store"})
