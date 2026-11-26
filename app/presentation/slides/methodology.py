"""Optional methodology / data-notes slide (slide_count 10 or appendix)."""

from __future__ import annotations

from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.formatting import truncate
from app.presentation.helpers import RenderContext, Run, add_text, add_title, new_slide, zone_label
from app.presentation.tables import CellStyle, Column, data_table
from app.schemas.request import KNOWN_CAVEAT_CODES

MAX_DEFS = 10


def render(ctx: RenderContext, spec: SlideSpec):
    P, G, T = ctx.P, ctx.G, ctx.T
    p = ctx.payload
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)
    top = G.content_top

    defs = p.metric_definitions[:MAX_DEFS]
    cols = [Column("Metric", 1.9, PP_ALIGN.LEFT), Column("Definition", 4.3, PP_ALIGN.LEFT),
            Column("Period", 1.5, PP_ALIGN.LEFT)]
    rows = [[CellStyle(truncate(m.label, 30), bold=True), CellStyle(truncate(m.definition, 95)),
             CellStyle(truncate(m.period_label, 28))] for m in defs]
    data_table(slide, ctx, G.margin_x, top, cols, rows, row_height=0.4, header_height=0.36,
               font_size=Pt(9), header_size=Pt(9), name="Metric definitions")
    if len(p.metric_definitions) > MAX_DEFS:
        add_text(slide, ctx, G.margin_x, top + Inches(0.36 + 0.4 * len(defs)) + Inches(0.05), Inches(7.7),
                 Inches(0.25), f"{len(p.metric_definitions) - MAX_DEFS} further definitions are listed in the speaker notes.",
                 size=T.caption, color=P.grey)

    rx = G.margin_x + Inches(8.1)
    rw = G.right - rx
    y = zone_label(slide, ctx, rx, top, rw, "Caveats applied in this deck")
    used = []
    for m in p.metric_definitions:
        for code in m.caveat_codes:
            if code not in used:
                used.append(code)
    for code in ("APPROX_HEADCOUNT", "VALUE_KEYWORD_MAPPING"):
        if code not in used:
            used.insert(0, code)
    paras = [[Run(f"{code}: ", bold=True, color=P.ink), Run(KNOWN_CAVEAT_CODES.get(code, "See definitions."),
                                                              color=P.grey_dark)] for code in used[:7]]
    add_text(slide, ctx, rx, y, rw, Inches(2.6), paras, size=Pt(9), space_after=Pt(3))
    y += Inches(2.7)
    y = zone_label(slide, ctx, rx, y, rw, "Data warnings from the backend")
    warns = [[Run(f"{w.code}: ", bold=True, color=P.ink), Run(truncate(w.message, 120), color=P.grey_dark)]
             for w in p.data_warnings[:4]] or [[Run("None supplied.", color=P.grey)]]
    add_text(slide, ctx, rx, y, rw, Inches(6.6) - y, warns, size=Pt(9), space_after=Pt(3))

    for m in p.metric_definitions:
        line = f"[{m.id}] {m.label}: {m.definition} Period: {m.period_label}. Source: {m.source}."
        if m.numerator_description:
            line += f" Numerator: {m.numerator_description}."
        if m.denominator_description:
            line += f" Denominator: {m.denominator_description}."
        ctx.notes.append(line)
    ctx.notes.append(caveats.HEADCOUNT_DISCLAIMER)
    ctx.notes.append(caveats.VALUES_DISCLAIMER)
    return slide
