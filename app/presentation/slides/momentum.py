"""Slide 3: recognition momentum (monthly series + financial-quarter totals)."""

from __future__ import annotations

from pptx.enum.text import MSO_ANCHOR
from pptx.util import Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.charts import column_chart
from app.presentation.helpers import (
    RenderContext, Run, add_text, add_title, caveat_box, evidence_text, metric_notes, new_slide, no_data,
    warnings_strip, zone_label,
)


def render(ctx: RenderContext, spec: SlideSpec):
    P, G, T = ctx.P, ctx.G, ctx.T
    p = ctx.payload
    per = p.metadata.period
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)

    left_w = Inches(8.0)
    right_x = G.margin_x + left_w + Inches(0.35)
    right_w = G.right - right_x
    top = G.content_top

    has_partial = (not per.is_closed) or any(not m.is_complete for m in p.trend.monthly) \
        or any(not q.is_complete for q in p.trend.quarterly)
    bottom = Inches(6.1) if has_partial else Inches(6.65)
    warn_drawn = False
    if has_partial:
        caveat_box(slide, ctx, G.margin_x, Inches(6.22), G.content_width, Inches(0.45), "Partial period",
                   "Outlined pale bars are incomplete periods and are not directly comparable with complete periods.")
    else:
        warn_drawn = warnings_strip(slide, ctx, "momentum", G.margin_x, Inches(6.22), G.content_width, Inches(0.45))
        if warn_drawn:
            bottom = Inches(6.1)

    # Monthly series ---------------------------------------------------------------
    y = zone_label(slide, ctx, G.margin_x, top, left_w, "Monthly Bravos (count)")
    months = p.trend.monthly
    chart_h = bottom - y - Inches(0.35)
    if months and any(m.total_bravos is not None for m in months):
        start_key, end_key = per.start_date.strftime("%Y-%m"), per.end_date.strftime("%Y-%m")
        highlight = {i for i, m in enumerate(months) if start_key <= m.period <= end_key}
        incomplete = {i for i, m in enumerate(months) if not m.is_complete}
        labels = [m.label + (" *" if not m.is_complete else "") for m in months]
        column_chart(slide, ctx, G.margin_x, y, left_w, chart_h, labels, [m.total_bravos for m in months],
                     highlight=highlight, incomplete=incomplete, name="Monthly trend chart",
                     category_size=Pt(9.5), label_size=Pt(9))
        legend = [Run("■ ", color=P.blue, size=Pt(11)), Run(f"Months in {per.label}   "),
                  Run("■ ", color=P.blue_light, size=Pt(11)), Run("Other months")]
        if incomplete:
            legend += [Run("   □ ", color=P.blue, size=Pt(11)), Run("Incomplete month (*)")]
        add_text(slide, ctx, G.margin_x, y + chart_h + Inches(0.05), left_w, Inches(0.3), [legend],
                 size=T.caption, color=P.grey, anchor=MSO_ANCHOR.MIDDLE)
    else:
        no_data(slide, ctx, G.margin_x, y, left_w, chart_h)

    # Quarter comparison ------------------------------------------------------------
    y = zone_label(slide, ctx, right_x, top, right_w, "Financial-year quarters (count)")
    quarters = p.trend.quarterly
    q_h = Inches(2.45)
    if quarters and any(q.total_bravos is not None for q in quarters):
        sel = {i for i, q in enumerate(quarters)
               if q.financial_year == per.financial_year and q.quarter == per.quarter}
        inc = {i for i, q in enumerate(quarters) if not q.is_complete}
        labels = [q.label.replace(" FY", "\nFY") + (" *" if not q.is_complete else "") for q in quarters]
        column_chart(slide, ctx, right_x, y, right_w, q_h, labels, [q.total_bravos for q in quarters],
                     highlight=sel, incomplete=inc, name="Quarterly chart", category_size=Pt(8.5),
                     label_size=Pt(8.5), gap_width=40)
    else:
        no_data(slide, ctx, right_x, y, right_w, q_h)

    y += q_h + Inches(0.2)
    s = p.summary
    if s.quarter_rank is not None:
        scope = s.rank_scope_label or f"of {s.quarters_in_history} quarters on record"
        add_text(slide, ctx, right_x, y, right_w, Inches(0.28), "QUARTER RANK", size=T.kpi_label, bold=True,
                 color=P.grey)
        add_text(slide, ctx, right_x, y + Inches(0.26), right_w, Inches(0.55),
                 [[Run(f"{s.quarter_rank}", size=Pt(30), bold=True, color=P.ink),
                   Run(f"  {scope}", size=T.small, color=P.grey)]], anchor=MSO_ANCHOR.TOP)
        y += Inches(0.95)
    ins = p.trend.insight
    if ins and y < bottom - Inches(0.5):
        add_text(slide, ctx, right_x, y, right_w, bottom - y,
                 [[Run(ins.text, size=T.body, color=P.ink)],
                  [Run(evidence_text(ctx, ins.evidence_metric_ids), size=T.caption,
                       color=P.grey if ins.evidence_metric_ids else P.amber)]], space_after=Pt(3))

    ids = ["monthly_trend", "quarter_rank"] + (ins.evidence_metric_ids if ins else [])
    ctx.notes.extend(metric_notes(ctx, dict.fromkeys(ids)))
    ctx.notes.append("Quarters are financial-year quarters (Q1 Apr–Jun). Monthly labels are calendar months.")
    return slide
