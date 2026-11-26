"""Slide 5: organisational collaboration (cross- vs within-domain + top flows)."""

from __future__ import annotations

from pptx.enum.text import MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.charts import bar_chart
from app.presentation.formatting import fmt_int, fmt_pct, truncate
from app.presentation.helpers import (
    RenderContext, Run, add_rect, add_text, add_title, metric_notes, new_slide, no_data, note_line,
    warnings_strip, zone_label,
)

MAX_FLOWS = 8


def render(ctx: RenderContext, spec: SlideSpec):
    P, G, T = ctx.P, ctx.G, ctx.T
    p = ctx.payload
    c = p.collaboration
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)

    left_w = Inches(4.1)
    top = G.content_top
    bottom = Inches(6.1) if warnings_strip(slide, ctx, "collaboration", G.margin_x, Inches(6.22),
                                           G.content_width, Inches(0.45)) else Inches(6.7)

    # Left: shares ----------------------------------------------------------------
    y = zone_label(slide, ctx, G.margin_x, top, left_w, "Share of Bravos (%)")
    for label, value, colour in (("Cross-domain", c.cross_domain_share_pct, P.blue),
                                 ("Within-domain", c.within_domain_share_pct, P.teal)):
        add_text(slide, ctx, G.margin_x, y, left_w, Inches(0.3), label.upper(), size=T.kpi_label, bold=True,
                 color=P.grey)
        add_text(slide, ctx, G.margin_x, y + Inches(0.26), left_w, Inches(0.75), fmt_pct(value),
                 size=Pt(40), bold=True, color=colour if value is not None else P.grey)
        y += Inches(1.1)

    if c.cross_domain_share_pct is not None and c.within_domain_share_pct is not None:
        total = c.cross_domain_share_pct + c.within_domain_share_pct
        bar_w = left_w
        cross_w = Emu(int(bar_w * (c.cross_domain_share_pct / total))) if total else 0
        add_rect(slide, G.margin_x, y, cross_w, Inches(0.22), fill=P.blue, name="Share bar: cross")
        add_rect(slide, G.margin_x + cross_w, y, bar_w - cross_w, Inches(0.22), fill=P.teal, name="Share bar: within")
        y += Inches(0.4)

    base = []
    if c.known_domain_bravos_denominator is not None:
        base.append(f"Base: {fmt_int(c.known_domain_bravos_denominator)} Bravos.")
    if c.denominator_description:
        base.append(c.denominator_description + ".")
    if c.null_domain_excluded:
        base.append(caveats.NULL_DOMAIN_NOTE)
    add_text(slide, ctx, G.margin_x, y, left_w, bottom - y, " ".join(base), size=T.small, color=P.grey_dark)

    # Right: top flows --------------------------------------------------------------
    rx = G.margin_x + left_w + Inches(0.45)
    rw = G.right - rx
    ry = zone_label(slide, ctx, rx, top, rw, "Largest giver → recipient domain flows (count)")
    flows = c.top_flows[:MAX_FLOWS]
    chart_h = bottom - ry - Inches(0.45)
    if flows:
        cats = [f"{truncate(f.giver_org, 22)} → {truncate(f.recipient_org, 22)}" for f in flows]
        vals = [f.count for f in flows]
        labels = [f"{f.count:,}" + (f"  ·  {f.share_pct:.1f}%" if f.share_pct is not None else "") for f in flows]
        bar_chart(slide, ctx, rx, ry, rw, chart_h, cats, [("Bravos", vals, P.blue)], custom_labels=[labels],
                  max_value=max(vals) * 1.25 if max(vals) else None, name="Top flows chart")
        cap = [(c.flow_share_basis.rstrip(".") + ".") if c.flow_share_basis else "Shares as supplied by the backend."]
        cap.append("The headline shares are backend-calculated, not derived from these flows.")
        note_line(slide, ctx, rx, ry + chart_h + Inches(0.05), rw, Inches(0.4), " ".join(cap))
    else:
        no_data(slide, ctx, rx, ry, rw, chart_h)

    ctx.notes.extend(metric_notes(ctx, ["cross_domain_share", "within_domain_share"]))
    return slide
