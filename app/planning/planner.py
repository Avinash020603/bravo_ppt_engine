"""Slide planning: decides which slides appear, in what order, with which titles.

Planning is separate from rendering so a future local narrative model could propose
titles/emphasis here, while rendering stays deterministic. Titles are built only from
supplied values; no causal or evaluative claims are generated.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Literal

from app.schemas.request import PresentationRequest
from app.services.validation import MAX_SCORECARD_ROWS

SlideKind = Literal[
    "cover", "snapshot", "momentum", "scorecard", "collaboration", "participation",
    "values", "programme_health", "actions", "methodology", "appendix_scorecard",
]

STANDARD_ORDER: list[SlideKind] = [
    "cover", "snapshot", "momentum", "scorecard", "collaboration",
    "participation", "values", "programme_health", "actions",
]


@dataclass(frozen=True)
class SlideSpec:
    kind: SlideKind
    title: str
    subtitle: str = ""
    options: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DeckPlan:
    audience: str
    slides: list[SlideSpec]

    @property
    def titles(self) -> list[str]:
        return [s.title for s in self.slides]


def main_deck_kinds(slide_count: int) -> list[SlideKind]:
    """8 = compact (collaboration slide omitted), 9 = standard, 10 = standard + methodology."""
    kinds = list(STANDARD_ORDER)
    if slide_count == 8:
        kinds.remove("collaboration")
    elif slide_count == 10:
        kinds.insert(len(kinds), "methodology")
    return kinds


def plan_deck(payload: PresentationRequest) -> DeckPlan:
    from app.planning import cxo_profile, domain_head_profile

    profile = cxo_profile if payload.presentation.audience == "cxo" else domain_head_profile
    kinds = main_deck_kinds(payload.presentation.slide_count)
    slides = [profile.spec_for(kind, payload) for kind in kinds]
    given = payload.narrative.slide_titles
    if given is not None:   # upstream takeaway titles replace the engine's own, slide by slide
        slides = [replace(s, title=getattr(given, s.kind, None) or s.title) for s in slides]

    if payload.presentation.include_appendix:
        if len(payload.organisation_scorecard.rows) > MAX_SCORECARD_ROWS:
            slides.append(profile.spec_for("appendix_scorecard", payload))
        if "methodology" not in kinds:
            slides.append(profile.spec_for("methodology", payload))
    return DeckPlan(payload.presentation.audience, slides)


def profile_slide_names(audience: str) -> list[str]:
    from app.planning import cxo_profile, domain_head_profile

    profile = cxo_profile if audience == "cxo" else domain_head_profile
    return [profile.GENERIC_TITLES[k] for k in STANDARD_ORDER]
