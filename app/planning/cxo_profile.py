"""CXO (company-wide) slide profile."""

from __future__ import annotations

from app.planning import titles
from app.planning.planner import SlideKind, SlideSpec
from app.schemas.request import PresentationRequest

GENERIC_TITLES: dict[str, str] = {
    "cover": "Executive cover",
    "snapshot": "Executive snapshot",
    "momentum": "Recognition momentum",
    "scorecard": "Domain performance scorecard",
    "collaboration": "Organisational collaboration",
    "participation": "Employee participation and reach",
    "values": "Company values recognised",
    "programme_health": "Programme health and recognition distribution",
    "actions": "Management attention and actions",
    "methodology": "Methodology and data notes",
    "appendix_scorecard": "Appendix: full domain scorecard",
}


def spec_for(kind: SlideKind, p: PresentationRequest) -> SlideSpec:
    period = p.metadata.period.label
    scope = p.scope.scope_label
    if kind == "cover":
        return SlideSpec(kind, p.metadata.report_title, f"{period}  ·  {scope}")
    if kind == "snapshot":
        return SlideSpec(kind, titles.snapshot_title(p), titles.snapshot_subtitle(p))
    if kind == "momentum":
        return SlideSpec(kind, titles.momentum_title(p), titles.momentum_subtitle(p))
    if kind == "scorecard":
        return SlideSpec(kind, GENERIC_TITLES[kind], titles.scorecard_subtitle(p), {"max_rows": 8})
    if kind == "collaboration":
        return SlideSpec(kind, titles.collaboration_title(p),
                         f"{scope}  ·  {period}  ·  Giver domain → recipient domain")
    if kind == "participation":
        return SlideSpec(kind, titles.participation_title(p),
                         f"{scope}  ·  {period}  ·  Unique givers and recipients against approximate headcount")
    if kind == "values":
        return SlideSpec(kind, titles.values_title(p), f"{scope}  ·  {period}  ·  {p.company_values.share_basis_label}")
    if kind == "programme_health":
        return SlideSpec(kind, GENERIC_TITLES[kind], f"{scope}  ·  {period}  ·  Data reliability and how evenly recognition is spread",
                         {"zone_left": "Programme reliability", "zone_right": "Recognition distribution"})
    if kind == "actions":
        has_actions = bool(p.narrative.actions)
        title = GENERIC_TITLES[kind] if has_actions else "Discussion points for leadership"
        return SlideSpec(kind, title, f"{scope}  ·  {period}  ·  Observed facts and recommended actions, each linked to evidence")
    if kind == "methodology":
        return SlideSpec(kind, GENERIC_TITLES[kind], f"Metric definitions and data caveats for {period}")
    if kind == "appendix_scorecard":
        return SlideSpec(kind, GENERIC_TITLES[kind], titles.scorecard_subtitle(p), {"max_rows": 12})
    raise ValueError(f"unknown slide kind {kind}")
