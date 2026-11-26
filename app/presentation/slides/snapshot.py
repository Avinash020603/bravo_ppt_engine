"""Slide 2: executive / domain snapshot KPI cards."""

from __future__ import annotations

from pptx.enum.text import MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.formatting import change_arrow, fmt_change, fmt_int
from app.presentation.helpers import (
    RenderContext, Run, add_rect, add_text, add_title, caveat_box, evidence_text, kpi_card, metric_notes,
    new_slide, warnings_strip,
)


def _change_card(prev_label: str | None, prev_total: int | None) -> list[str]:
    if not prev_label:
        return ["Comparison period not supplied"]
    lines = [f"vs {prev_label}"]
    if prev_total is not None:
        lines.append(f"{prev_total:,} Bravos")
    return lines


def render(ctx: RenderContext, spec: SlideSpec):
    P, G, T = ctx.P, ctx.G, ctx.T
    p = ctx.payload
    s = p.summary
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)

    qoq = fmt_change(s.qoq_change_pct, s.qoq_is_new)
    yoy = fmt_change(s.yoy_change_pct, s.yoy_is_new)
    arrow = lambda v: Run(f"{change_arrow(v)} ", size=Pt(20), color=P.grey) if change_arrow(v) else None  # noqa: E731

    if ctx.is_domain:
        cards = [
            ("Bravos given", fmt_int(s.bravos_given), ["By people in the domain"], None, P.blue),
            ("Bravos received", fmt_int(s.bravos_received), ["By people in the domain"], None, P.blue),
            ("Change vs prev. quarter", qoq, _change_card(s.previous_period_label, s.previous_period_total),
             arrow(s.qoq_change_pct), P.teal),
            ("Change vs last year", yoy, _change_card(s.prior_year_period_label, s.prior_year_period_total),
             arrow(s.yoy_change_pct), P.teal),
            ("Unique givers", fmt_int(s.unique_givers), ["Gave at least one Bravo"], None, P.blue),
            ("Unique recipients", fmt_int(s.unique_recipients), ["Received at least one Bravo"], None, P.blue),
        ]
        value_size = Pt(30)
        ids = ["total_bravos", "qoq_change_pct", "yoy_change_pct", "unique_givers", "unique_recipients"]
    else:
        cards = [
            ("Total Bravos", fmt_int(s.total_bravos), [ctx.period_label], None, P.blue),
            ("Change vs prev. quarter", qoq, _change_card(s.previous_period_label, s.previous_period_total),
             arrow(s.qoq_change_pct), P.teal),
            ("Change vs last year", yoy, _change_card(s.prior_year_period_label, s.prior_year_period_total),
             arrow(s.yoy_change_pct), P.teal),
            ("Unique givers", fmt_int(s.unique_givers), ["Gave at least one Bravo"], None, P.blue),
            ("Unique recipients", fmt_int(s.unique_recipients), ["Received at least one Bravo"], None, P.blue),
        ]
        value_size = Pt(36)
        ids = ["total_bravos", "qoq_change_pct", "yoy_change_pct", "unique_givers", "unique_recipients"]

    n = len(cards)
    if n > 5:  # narrow cards: the sign already conveys direction, drop the arrow to avoid wrapping
        cards = [(lbl, val, sub, None, acc) for lbl, val, sub, _, acc in cards]
    gap = Inches(0.2)
    card_w = Emu(int((G.content_width - gap * (n - 1)) / n))
    y, h = G.content_top + Inches(0.05), Inches(2.3)
    for i, (label, value, sub, prefix, accent) in enumerate(cards):
        kpi_card(slide, ctx, G.margin_x + i * (card_w + gap), y, card_w, h, label, value, sub,
                 accent=accent, value_size=value_size, value_prefix=prefix)

    # Context strip: comparison bases and quarter rank (only what is supplied).
    cy = Inches(4.2)
    context = []
    if ctx.is_domain and s.total_bravos is not None:
        context.append(("Domain Bravos (given or received)", f"{s.total_bravos:,} in {ctx.period_label}"))
    if s.previous_period_label:
        context.append(("Previous quarter", f"{s.previous_period_label}: {fmt_int(s.previous_period_total)} Bravos"))
    if s.prior_year_period_label:
        context.append(("Same quarter last year",
                        f"{s.prior_year_period_label}: {fmt_int(s.prior_year_period_total)} Bravos"))
    if s.quarter_rank is not None:
        scope = s.rank_scope_label or f"of {s.quarters_in_history} quarters on record"
        context.append(("Quarter rank", f"{s.quarter_rank} {scope}"))
    if context:
        col_w = Emu(int(G.content_width / len(context)))
        for i, (label, value) in enumerate(context):
            x = G.margin_x + i * col_w
            add_text(slide, ctx, x, cy, col_w - Inches(0.2), Inches(0.28), label.upper(), size=T.caption,
                     bold=True, color=P.grey)
            add_text(slide, ctx, x, cy + Inches(0.28), col_w - Inches(0.2), Inches(0.5), value, size=T.body,
                     color=P.ink)

    # Executive summary (rendered only as supplied, with evidence or a validation label).
    es = p.narrative.executive_summary
    bottom_reserved = 0
    if not p.metadata.period.is_closed:
        caveat_box(slide, ctx, G.margin_x, Inches(6.2), G.content_width, Inches(0.45), "Partial period",
                   caveats.PARTIAL_PERIOD_NOTE)
        bottom_reserved = Inches(0.55)
    elif warnings_strip(slide, ctx, "snapshot", G.margin_x, Inches(6.2), G.content_width, Inches(0.45)):
        bottom_reserved = Inches(0.55)
    if es:
        ey = Inches(5.05)
        eh = Inches(1.5) - bottom_reserved
        add_rect(slide, G.margin_x, ey, G.content_width, eh, fill=P.background, name="Executive summary")
        add_rect(slide, G.margin_x, ey, Inches(0.06), eh, fill=P.blue)
        add_text(slide, ctx, G.margin_x + Inches(0.3), ey + Inches(0.12), G.content_width - Inches(0.5), eh - Inches(0.2),
                 [[Run("EXECUTIVE SUMMARY", size=T.kpi_label, bold=True, color=P.blue)],
                  [Run(es.text, size=Pt(15), color=P.ink)],
                  [Run(evidence_text(ctx, es.evidence_metric_ids), size=T.caption,
                       color=P.grey if es.evidence_metric_ids else P.amber)]],
                 space_after=Pt(4), anchor=MSO_ANCHOR.MIDDLE)
        ids += es.evidence_metric_ids
    ctx.notes.extend(metric_notes(ctx, dict.fromkeys(ids)))
    ctx.notes.append("Changes are shown neutrally: BRAVO has no approved KPI targets, so no good/bad colouring is applied.")
    return slide
