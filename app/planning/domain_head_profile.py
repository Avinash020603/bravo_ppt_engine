"""Domain Head (single authorised domain) slide profile."""

from __future__ import annotations

from app.planning import titles
from app.planning.planner import SlideKind, SlideSpec
from app.schemas.request import PresentationRequest

GENERIC_TITLES: dict[str, str] = {
    "cover": "Domain cover",
    "snapshot": "Domain snapshot",
    "momentum": "Domain momentum",
    "scorecard": "Business / unit scorecard",
    "collaboration": "Collaboration",
    "participation": "Participation and engagement",
    "values": "Values recognised",
    "programme_health": "Units requiring attention",
    "actions": "Domain action plan",
    "methodology": "Methodology and data notes",
    "appendix_scorecard": "Appendix: full scorecard",
}

LEVEL_TITLE = {"business": "Business", "unit": "Unit"}


def spec_for(kind: SlideKind, p: PresentationRequest) -> SlideSpec:
    period = p.metadata.period.label
    domain = p.scope.domain_name or p.scope.scope_label
    level = LEVEL_TITLE.get(p.organisation_scorecard.row_level, "Business")
    if kind == "cover":
        return SlideSpec(kind, p.metadata.report_title, f"{domain}  ·  {period}")
    if kind == "snapshot":
        return SlideSpec(kind, titles.snapshot_title(p, domain), titles.snapshot_subtitle(p))
    if kind == "momentum":
        return SlideSpec(kind, titles.momentum_title(p), titles.momentum_subtitle(p))
    if kind == "scorecard":
        return SlideSpec(kind, f"{level} scorecard: {domain}", titles.scorecard_subtitle(p), {"max_rows": 8})
    if kind == "collaboration":
        return SlideSpec(kind, titles.collaboration_title(p),
                         f"{domain}  ·  {period}  ·  Within-domain vs cross-domain recognition")
    if kind == "participation":
        return SlideSpec(kind, titles.participation_title(p),
                         f"{domain}  ·  {period}  ·  {level}-level participation against approximate headcount")
    if kind == "values":
        return SlideSpec(kind, titles.values_title(p), f"{domain}  ·  {period}  ·  {p.company_values.share_basis_label}")
    if kind == "programme_health":
        return SlideSpec(kind, GENERIC_TITLES[kind], f"{domain}  ·  {period}  ·  Data gaps, low participation and concentration",
                         {"zone_left": "Data and participation exceptions", "zone_right": "Recognition distribution"})
    if kind == "actions":
        title = GENERIC_TITLES[kind] if p.narrative.actions else "Discussion points for the domain leadership"
        return SlideSpec(kind, title, f"{domain}  ·  {period}  ·  Observed facts and recommended actions, each linked to evidence")
    if kind == "methodology":
        return SlideSpec(kind, GENERIC_TITLES[kind], f"Metric definitions and data caveats for {period}")
    if kind == "appendix_scorecard":
        return SlideSpec(kind, f"Appendix: full {level.lower()} scorecard", titles.scorecard_subtitle(p), {"max_rows": 12})
    raise ValueError(f"unknown slide kind {kind}")
