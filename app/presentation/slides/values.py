"""Slide 7: company values recognised, with the mandatory keyword-mapping methodology note."""

from __future__ import annotations

from pptx.util import Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.charts import bar_chart
from app.presentation.formatting import fmt_int, fmt_pct, truncate
from app.presentation.helpers import (
    RenderContext, add_title, caveat_box, kpi_card, metric_notes, new_slide, no_data, note_line,
    warnings_strip, zone_label,
)


def render(ctx: RenderContext, spec: SlideSpec):
    P, G = ctx.P, ctx.G
    p = ctx.payload
    cv = p.company_values
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)

    caveat_box(slide, ctx, G.margin_x, Inches(6.22), G.content_width, Inches(0.45), "Methodology",
               caveats.VALUES_DISCLAIMER, name="Values methodology disclaimer")

    top = G.content_top
    left_w = Inches(3.9)
    kpi_card(slide, ctx, G.margin_x, top, left_w, Inches(1.75), "Value Bravos", fmt_int(cv.total_value_bravos),
             [f"of {fmt_int(cv.all_bravos_denominator)} Bravos in scope"])
    kpi_card(slide, ctx, G.margin_x, top + Inches(1.95), left_w, Inches(2.05), "Share of Bravos in scope",
             fmt_pct(cv.value_share_pct), [cv.share_basis_label], accent=P.teal)
    if not warnings_strip(slide, ctx, "values", G.margin_x, Inches(5.68), G.content_width, Inches(0.45)):
        note_line(slide, ctx, G.margin_x, top + Inches(4.15), left_w, Inches(0.6),
                  "Distribution of recognition only; it is not evidence of cultural adoption and has no target.")

    rx = G.margin_x + left_w + Inches(0.45)
    rw = G.right - rx
    ry = zone_label(slide, ctx, rx, top, rw, "Bravos by company value (count · share)")
    items = cv.values
    chart_bottom = Inches(5.45)
    if items and any(v.count is not None for v in items):
        cats = [truncate(v.value_label, 30) for v in items]
        counts = [v.count for v in items]
        labels = [f"{fmt_int(v.count)}" + (f"  ·  {v.share_pct:.1f}%" if v.share_pct is not None else "")
                  for v in items]
        vmax = max(c for c in counts if c is not None)
        bar_chart(slide, ctx, rx, ry, rw, chart_bottom - ry, cats, [("Value Bravos", counts, P.blue)],
                  custom_labels=[labels], max_value=vmax * 1.25 if vmax else None, gap_width=55,
                  category_size=Pt(11), label_size=Pt(10.5), name="Values chart")
        if cv.value_item_share_basis:
            note_line(slide, ctx, rx, chart_bottom + Inches(0.02), rw, Inches(0.22),
                      f"Share column: {cv.value_item_share_basis}.")
    else:
        no_data(slide, ctx, rx, ry, rw, chart_bottom - ry)

    ctx.notes.extend(metric_notes(ctx, ["value_share_pct", "value_distribution"]))
    ctx.notes.append("Methodology (mandatory): " + caveats.VALUES_DISCLAIMER)
    ctx.notes.append(f"Value method: {cv.value_method}; validated by HR: {cv.methodology_validated_by_hr}.")
    return slide
