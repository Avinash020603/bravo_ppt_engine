"""Response models for the engine API."""

from __future__ import annotations

from pydantic import BaseModel


class IssueOut(BaseModel):
    path: str
    message: str
    code: str


class ValidationResponse(BaseModel):
    valid: bool
    schema_version: str | None = None
    audience: str | None = None
    errors: list[IssueOut] = []
    warnings: list[IssueOut] = []
    planned_slides: list[str] = []


class SlideProfileOut(BaseModel):
    audience: str
    slide_counts: list[int]
    default_slide_count: int
    slides: list[str]


class CapabilitiesResponse(BaseModel):
    engine_version: str
    schema_version: str
    supported_schema_major: int
    audiences: list[str]
    themes: list[str]
    slide_profiles: list[SlideProfileOut]
    output_formats: list[str]
    external_network_calls: bool


class HealthResponse(BaseModel):
    status: str
    engine_version: str
    environment: str
    auth_configured: bool
