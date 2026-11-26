"""Slide 1: executive / domain cover."""

from __future__ import annotations

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation.formatting import fmt_date
from app.presentation.helpers import RenderContext, Run, add_rect, add_text, new_slide
from app.presentation.theme import rgb

MUTED = rgb("#A9C3E0")
LABEL = rgb("#7F9BB8")


def render(ctx: RenderContext, spec: SlideSpec):
    P, G = ctx.P, ctx.G
    p = ctx.payload
    md, per = p.metadata, p.metadata.period
    slide = new_slide(ctx, background=P.navy)

    # Restrained geometric accent on the right edge (native shapes, no imagery).
    accent = add_rect(slide, Inches(9.35), 0, Inches(3.983), G.height, fill=P.cover_accent,
                      shape=MSO_SHAPE.PARALLELOGRAM, name="Cover accent")
    accent.adjustments[0] = 0.32
    add_rect(slide, Inches(11.55), 0, Inches(1.783), G.height, fill=rgb("#173A5A"), name="Cover accent 2")
    add_rect(slide, Inches(0.8), Inches(2.25), Inches(0.08), Inches(1.75), fill=P.teal, name="Title bar")

    add_text(slide, ctx, Inches(1.1), Inches(1.35), Inches(6), Inches(0.4), "BRAVO",
             size=Pt(14), bold=True, color=MUTED, name="Brand")
    add_text(slide, ctx, Inches(1.1), Inches(2.15), Inches(8.6), Inches(1.05), spec.title,
             size=Pt(44), bold=True, color=P.white, anchor=MSO_ANCHOR.TOP, name="Cover title")
    scope = p.scope.domain_name if ctx.is_domain else p.scope.scope_label
    add_text(slide, ctx, Inches(1.1), Inches(3.25), Inches(8.6), Inches(0.75),
             [[Run(per.label, bold=True, color=P.white), Run(f"   ·   {scope}", color=MUTED)]],
             size=Pt(24), anchor=MSO_ANCHOR.TOP, name="Cover subtitle")

    details = [("Reporting period", f"{fmt_date(per.start_date)} – {fmt_date(per.end_date)}")]
    details.append(("Data through", fmt_date(per.data_through) if per.data_through else "Not supplied"))
    details.append(("Generated", fmt_date(md.generated_at)))
    if not per.is_closed:
        details.append(("Status", "Partial period"))
    x = Inches(1.1)
    for label, value in details:
        add_text(slide, ctx, x, Inches(4.75), Inches(2.5), Inches(0.3), label.upper(),
                 size=Pt(10), bold=True, color=LABEL)
        add_text(slide, ctx, x, Inches(5.05), Inches(2.6), Inches(0.4), value, size=Pt(15), color=P.white)
        x += Inches(2.75)

    add_text(slide, ctx, Inches(1.1), Inches(6.62), Inches(6.5), Inches(0.35), md.confidentiality,
             size=Pt(11), color=MUTED, anchor=MSO_ANCHOR.MIDDLE, name="Confidentiality")
    if md.data_label:
        add_text(slide, ctx, Inches(1.1), Inches(6.25), Inches(7.8), Inches(0.35), md.data_label.upper(),
                 size=Pt(10.5), bold=True, color=P.amber, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.LEFT,
                 name="Data label")
    ctx.notes.append(f"{spec.title}: {per.label} ({fmt_date(per.start_date)} – {fmt_date(per.end_date)}), "
                     f"{p.scope.scope_label}. Financial-year quarters: Q1 Apr–Jun, Q2 Jul–Sep, Q3 Oct–Dec, Q4 Jan–Mar.")
    return slide
