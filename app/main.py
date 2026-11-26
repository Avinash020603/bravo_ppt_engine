"""FastAPI application factory.

Run locally:  uvicorn app.main:app --host 127.0.0.1 --port 8085
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from app import __version__
from app.api.routes import api, public
from app.api.security import BodySizeLimitMiddleware
from app.core.config import Settings, get_settings
from app.schemas.request import PresentationRequest

log = logging.getLogger("bravo_ppt_engine")


def _install_openapi(app: FastAPI) -> None:
    """Expose the payload contract in Swagger even though handlers read the raw body
    (so version checks and NaN rejection happen before model validation)."""

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
        model = PresentationRequest.model_json_schema(ref_template="#/components/schemas/{model}")
        defs = model.pop("$defs", {})
        comps = schema.setdefault("components", {}).setdefault("schemas", {})
        comps.update(defs)
        comps["PresentationRequest"] = model
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if not settings.is_development and not settings.auth_configured:
        # Fail closed: never run a non-development instance without authentication.
        raise RuntimeError("ENGINE_API_KEY must be set when ENGINE_ENV is not 'development'")

    app = FastAPI(
        title="BRAVO Executive PowerPoint Engine",
        version=__version__,
        description="Standalone, local JSON-to-PPTX engine. No database access, no external services.",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.include_router(public)
    app.include_router(api)
    _install_openapi(app)

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):  # pragma: no cover - defensive
        # Log only the exception type: messages could echo payload content.
        log.error("unhandled error: %s", type(exc).__name__)
        return JSONResponse({"detail": "Internal error while processing the request"}, status_code=500)

    if not settings.auth_configured:
        log.warning("API-key authentication is DISABLED (development mode). Bind to localhost only.")
    return app


app = create_app()
