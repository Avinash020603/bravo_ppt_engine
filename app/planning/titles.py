"""Grounded, deterministic slide titles. Each builder returns a neutral fallback when the
values needed for a takeaway title are missing. No causes or judgements are asserted."""

from __future__ import annotations

from app.presentation.formatting import direction_word, fmt_date
from app.schemas.request import PresentationRequest

ROW_NOUN = {"domain": "domain", "business": "business", "unit": "unit"}
ROW_NOUN_PLURAL = {"domain": "domains", "business": "businesses", "unit": "units"}


def snapshot_title(p: PresentationRequest, subject: str | None = None) -> str:
    s = p.summary
    period = p.metadata.period.label
    lead = f"{subject}: " if subject else ""
    if s.total_bravos is None:
        return f"{lead}Snapshot for {period}"
    base = f"{lead}{s.total_bravos:,} Bravos in {period}"
    if s.qoq_change_pct is not None:
        word = direction_word(s.qoq_change_pct)
        prev = s.previous_period_label or "the previous quarter"
        if word == "unchanged":
            return f"{base}, unchanged on {prev}"
        return f"{base}, {word} {abs(s.qoq_change_pct):.1f}% on {prev}"
    return base


def snapshot_subtitle(p: PresentationRequest) -> str:
    s, per = p.summary, p.metadata.period
    parts = [p.scope.scope_label, f"{fmt_date(per.start_date)} – {fmt_date(per.end_date)}"]
    comps = [x for x in (s.previous_period_label, s.prior_year_period_label) if x]
    if comps:
        parts.append("compared with " + " and ".join(comps))
    return "  ·  ".join(parts)


def momentum_title(p: PresentationRequest) -> str:
    s, period = p.summary, p.metadata.period.label
    if s.quarter_rank is not None and s.quarters_in_history:
        if s.quarter_rank == 1 and s.quarters_in_history > 1:
            return f"{period} is the highest of {s.quarters_in_history} financial quarters on record"
        return f"{period} ranks {s.quarter_rank} of {s.quarters_in_history} financial quarters on record"
    return "Recognition momentum: monthly and quarterly Bravos"


def momentum_subtitle(p: PresentationRequest) -> str:
    m = p.trend.monthly
    window = f"Monthly Bravos, {m[0].label} – {m[-1].label}" if m else "Monthly Bravos"
    return f"{p.scope.scope_label}  ·  {window}  ·  Financial-year quarters (Q1 = Apr–Jun)"


def scorecard_subtitle(p: PresentationRequest) -> str:
    sc = p.organisation_scorecard
    return (f"{p.scope.scope_label}  ·  {p.metadata.period.label}  ·  Change columns refer to Bravos {sc.change_basis}"
            f"  ·  Rows in backend priority order")


def collaboration_title(p: PresentationRequest) -> str:
    c = p.collaboration.cross_domain_share_pct
    if c is None:
        return "Organisational collaboration"
    if p.presentation.audience == "domain_head":
        return f"{c:.1f}% of {p.scope.domain_name}'s Bravos involved another domain"
    return f"{c:.1f}% of Bravos crossed domain boundaries"


def participation_title(p: PresentationRequest) -> str:
    g = p.participation.giver_participation_pct
    if g is None:
        return "Employee participation and reach"
    return f"Indicative giver participation of {g:.1f}% in {p.metadata.period.label}"


def values_title(p: PresentationRequest) -> str:
    v = p.company_values.value_share_pct
    if v is None:
        return "Company values recognised"
    return f"{v:.1f}% of Bravos in scope were mapped to a company value"
