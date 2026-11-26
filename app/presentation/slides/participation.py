"""Slide 6: employee participation and reach, with the mandatory headcount disclaimer."""

from __future__ import annotations

from pptx.util import Emu, Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.charts import bar_chart
from app.presentation.formatting import fmt_int, fmt_number, fmt_pct, truncate
from app.presentation.helpers import (
    RenderContext, Run, add_text, add_title, caveat_box, kpi_card, metric_notes, new_slide, no_data,
    warnings_strip, zone_label,
)
from app.schemas.request import KNOWN_CAVEAT_CODES

MAX_ROWS = 8
LEVEL_PLURAL = {"domain": "domain", "business": "business", "unit": "unit"}


def render(ctx: RenderContext, spec: SlideSpec):
    P, G, T = ctx.P, ctx.G, ctx.T
    p = ctx.payload
    pa = p.participation
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)

    # Mandatory, always-visible disclaimer (engine-owned wording).
    caveat_box(slide, ctx, G.margin_x, Inches(6.22), G.content_width, Inches(0.45), "* Indicative",
               caveats.HEADCOUNT_DISCLAIMER, name="Headcount disclaimer")

    top = G.content_top
    left_w = Inches(4.7)
    gap = Inches(0.2)
    card_w = Emu(int((left_w - gap) / 2))
    card_h = Inches(1.45)
    cards = [
        ("Unique givers", fmt_int(pa.unique_givers), [pa.period_label or ctx.period_label]),
        ("Unique recipients", fmt_int(pa.unique_recipients), [pa.period_label or ctx.period_label]),
        ("Giver participation*", fmt_pct(pa.giver_participation_pct), ["Of approx. headcount"]),
        ("Recipient reach*", fmt_pct(pa.recipient_participation_pct), ["Of approx. headcount"]),
    ]
    for i, (label, value, sub) in enumerate(cards):
        x = G.margin_x + (i % 2) * (card_w + gap)
        y = top + (i // 2) * (card_h + gap)
        kpi_card(slide, ctx, x, y, card_w, card_h, label, value, sub, value_size=Pt(28),
                 accent=P.blue if i % 2 == 0 else P.teal)

    y = top + 2 * card_h + gap + Inches(0.1)
    add_text(slide, ctx, G.margin_x, y, left_w, Inches(0.3),
             [[Run("Approximate population: ", bold=True, color=P.ink),
               Run(f"≈{fmt_int(pa.population_count_approx)} employee records in BRAVO data"
                   if pa.population_count_approx is not None else "not available", color=P.grey_dark)]],
             size=T.small)
    y += Inches(0.36)
    for ind in pa.supporting_indicators[:2]:
        flags = [c for c in ind.caveat_codes if c not in ("APPROX_HEADCOUNT",)]
        caveat = "; ".join(KNOWN_CAVEAT_CODES.get(c, c) for c in flags)
        paras = [[Run(f"{ind.label}: ", bold=True, color=P.ink), Run(fmt_number(ind.value, ind.unit), bold=True,
                                                                      color=P.ink),
                  Run(f"   {ind.window_label}", color=P.grey)]]
        if caveat:
            paras.append([Run(caveat, size=T.caption, color=P.amber)])
        add_text(slide, ctx, G.margin_x, y, left_w, Inches(0.42), paras, size=T.small, space_after=Pt(0))
        y += Inches(0.44)

    # Right: participation by organisation ---------------------------------------------
    rx = G.margin_x + left_w + Inches(0.45)
    rw = G.right - rx
    level = LEVEL_PLURAL.get(pa.row_level or "", "organisation")
    ry = zone_label(slide, ctx, rx, top, rw, f"Participation by {level} (indicative %)*")
    has_warn = bool(ctx.warnings_for("participation"))
    bottom = Inches(5.55) if has_warn else Inches(6.05)
    rows = pa.rows[:MAX_ROWS]
    if rows:
        cats = [truncate(r.label, 26) for r in rows]
        g = [r.giver_participation_pct for r in rows]
        rc = [r.recipient_participation_pct for r in rows]
        vmax = max([v for v in g + rc if v is not None] or [0])
        bar_chart(slide, ctx, rx, ry, rw, bottom - ry, cats,
                  [("Giver participation %", g, P.blue), ("Recipient reach %", rc, P.teal)],
                  number_format='0.0"%"', legend=True, gap_width=60, overlap=-5, label_size=Pt(9),
                  category_size=Pt(10), max_value=min(100.0, vmax * 1.2) if vmax else None,
                  name="Participation chart")
        if len(pa.rows) > MAX_ROWS:
            add_text(slide, ctx, rx, bottom, rw, Inches(0.2), f"{len(pa.rows) - MAX_ROWS} further rows not shown.",
                     size=T.caption, color=P.grey)
    else:
        no_data(slide, ctx, rx, ry, rw, bottom - ry)
    if has_warn:
        warnings_strip(slide, ctx, "participation", rx, Inches(5.65), rw, Inches(0.45))

    ctx.notes.extend(metric_notes(ctx, ["unique_givers", "unique_recipients", "giver_participation_pct",
                                        "recipient_participation_pct"]))
    ctx.notes.append("Disclaimer (mandatory): " + caveats.HEADCOUNT_DISCLAIMER)
    if pa.required_disclaimer.strip() != caveats.HEADCOUNT_DISCLAIMER:
        ctx.notes.append("Backend-supplied disclaimer: " + pa.required_disclaimer)
    return slide
