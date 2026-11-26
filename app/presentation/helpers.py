"""Reusable native-shape building blocks: text, cards, caveats, title, footer, notes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence, Union

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.presentation import Presentation
from pptx.slide import Slide
from pptx.util import Emu, Inches, Pt

from app.presentation import caveats
from app.presentation.formatting import fmt_date
from app.presentation.theme import Theme
from app.schemas.request import DataWarning, PresentationRequest


# --------------------------------------------------------------------------- context

@dataclass
class RenderContext:
    prs: Presentation
    payload: PresentationRequest
    theme: Theme
    slide_number: int = 0
    total_slides: int = 0
    notes: list[str] = field(default_factory=list)

    @property
    def P(self):  # noqa: N802 - short alias for palette
        return self.theme.palette

    @property
    def T(self):  # noqa: N802
        return self.theme.type

    @property
    def G(self):  # noqa: N802
        return self.theme.grid

    @property
    def period_label(self) -> str:
        return self.payload.metadata.period.label

    @property
    def is_domain(self) -> bool:
        return self.payload.presentation.audience == "domain_head"

    def metric_label(self, metric_id: str) -> str:
        for m in self.payload.metric_definitions:
            if m.id == metric_id:
                return m.label
        return metric_id

    def warnings_for(self, section: str) -> list[DataWarning]:
        return [w for w in self.payload.data_warnings if section in w.applies_to]


# --------------------------------------------------------------------------- primitives

@dataclass
class Run:
    text: str
    size: Pt | None = None
    bold: bool | None = None
    color: RGBColor | None = None
    italic: bool | None = None


Paragraph = Union[str, Sequence[Run]]


def add_text(
    slide: Slide,
    ctx: RenderContext,
    x: int, y: int, w: int, h: int,
    paragraphs: Paragraph | Sequence[Paragraph],
    *,
    size: Pt | None = None,
    bold: bool = False,
    color: RGBColor | None = None,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    italic: bool = False,
    space_after: Pt | None = None,
    line_spacing: float | None = None,
    margin: int = 0,
    name: str | None = None,
):
    """Add a word-wrapped, fixed-size text box. ``paragraphs`` may be a string, a list of
    strings, or a list of Run sequences for mixed formatting inside one paragraph."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = margin
    if isinstance(paragraphs, str) or (paragraphs and isinstance(paragraphs[0], Run)):
        paragraphs = [paragraphs]  # type: ignore[list-item]
    for i, para in enumerate(paragraphs):  # type: ignore[arg-type]
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if space_after is not None:
            p.space_after = space_after
        if line_spacing is not None:
            p.line_spacing = line_spacing
        runs = [Run(para)] if isinstance(para, str) else list(para)
        for r in runs:
            run = p.add_run()
            run.text = r.text
            f = run.font
            f.name = ctx.T.font
            f.size = r.size or size or ctx.T.body
            f.bold = bold if r.bold is None else r.bold
            f.italic = italic if r.italic is None else r.italic
            f.color.rgb = r.color or color or ctx.P.ink
    return tb


def add_rect(
    slide: Slide,
    x: int, y: int, w: int, h: int,
    *,
    fill: RGBColor | None = None,
    line: RGBColor | None = None,
    line_w: Pt = Pt(0.75),
    shape=MSO_SHAPE.RECTANGLE,
    name: str | None = None,
):
    shp = slide.shapes.add_shape(shape, x, y, w, h)
    if name:
        shp.name = name
    shp.shadow.inherit = False
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = line_w
    if shp.has_text_frame:
        shp.text_frame.text = ""
    return shp


def add_rule(slide: Slide, x1: int, y1: int, x2: int, y2: int, color: RGBColor, width: Pt = Pt(0.75)):
    """Crisp hairline (horizontal or vertical) drawn as a thin filled rectangle."""
    if y1 == y2:
        return add_rect(slide, x1, y1, x2 - x1, width, fill=color, name="Rule")
    return add_rect(slide, x1, y1, width, y2 - y1, fill=color, name="Rule")


# --------------------------------------------------------------------------- slide scaffolding

def new_slide(ctx: RenderContext, background: RGBColor | None = None) -> Slide:
    slide = ctx.prs.slides.add_slide(ctx.prs.slide_layouts[6])  # blank
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = background or ctx.P.white
    return slide


def add_title(slide: Slide, ctx: RenderContext, title: str, subtitle: str | None = None) -> None:
    G, P, T = ctx.G, ctx.P, ctx.T
    add_rect(slide, G.margin_x, Inches(0.3), Inches(0.55), Inches(0.06), fill=P.blue, name="Title accent")
    add_text(slide, ctx, G.margin_x, G.title_top, G.content_width, G.title_height, title,
             size=T.title, bold=True, color=P.ink, anchor=MSO_ANCHOR.MIDDLE, name="Title")
    if subtitle:
        add_text(slide, ctx, G.margin_x, G.subtitle_top, G.content_width, G.subtitle_height, subtitle,
                 size=T.subtitle, color=P.grey, anchor=MSO_ANCHOR.TOP, name="Subtitle")


def add_footer(slide: Slide, ctx: RenderContext) -> None:
    G, P, T = ctx.G, ctx.P, ctx.T
    md = ctx.payload.metadata
    add_rule(slide, G.margin_x, G.footer_rule, G.right, G.footer_rule, P.border)
    parts = ["BRAVO", md.confidentiality, ctx.period_label]
    if md.period.data_through:
        parts.append(f"Data through {fmt_date(md.period.data_through)}")
    if not md.period.is_closed:
        parts.append("Partial period")
    add_text(slide, ctx, G.margin_x, G.footer_top, Inches(7.6), G.footer_height, "   |   ".join(parts),
             size=T.footer, color=P.grey, anchor=MSO_ANCHOR.MIDDLE, name="Footer")
    if md.data_label:
        add_text(slide, ctx, Inches(8.3), G.footer_top, Inches(3.85), G.footer_height, md.data_label,
                 size=T.footer, color=P.amber, bold=True, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE,
                 name="Data label")
    add_text(slide, ctx, G.right - Inches(0.5), G.footer_top, Inches(0.5), G.footer_height, str(ctx.slide_number),
             size=T.footer, color=P.grey, bold=True, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE,
             name="Slide number")


def set_notes(slide: Slide, ctx: RenderContext, lines: Iterable[str]) -> None:
    text = "\n".join(line for line in lines if line)
    if text:
        slide.notes_slide.notes_text_frame.text = text


def metric_notes(ctx: RenderContext, metric_ids: Iterable[str]) -> list[str]:
    """Speaker-note lines with the definitions of metrics shown on a slide."""
    out = []
    by_id = {m.id: m for m in ctx.payload.metric_definitions}
    for mid in metric_ids:
        m = by_id.get(mid)
        if not m:
            continue
        line = f"[{m.id}] {m.label}: {m.definition} ({m.period_label}; source: {m.source})"
        if m.caveat_codes:
            line += f" Caveats: {', '.join(m.caveat_codes)}."
        out.append(line)
    return out


# --------------------------------------------------------------------------- components

def zone_label(slide: Slide, ctx: RenderContext, x: int, y: int, w: int, text: str) -> int:
    """Small uppercase section label with a hairline underneath. Returns the y below it."""
    add_text(slide, ctx, x, y, w, Inches(0.28), text.upper(), size=ctx.T.kpi_label, bold=True,
             color=ctx.P.blue, anchor=MSO_ANCHOR.BOTTOM)
    add_rule(slide, x, y + Inches(0.32), x + w, y + Inches(0.32), ctx.P.border)
    return y + Inches(0.42)


def kpi_card(
    slide: Slide,
    ctx: RenderContext,
    x: int, y: int, w: int, h: int,
    label: str,
    value: str,
    sub: Sequence[str] = (),
    *,
    accent: RGBColor | None = None,
    value_size: Pt | None = None,
    value_prefix: Run | None = None,
    fill: RGBColor | None = None,
) -> None:
    P, T = ctx.P, ctx.T
    add_rect(slide, x, y, w, h, fill=fill or P.white, line=P.border, name=f"KPI card: {label}")
    add_rect(slide, x, y, w, Inches(0.06), fill=accent or P.blue)
    pad = Inches(0.2)
    add_text(slide, ctx, x + pad, y + Inches(0.2), w - 2 * pad, Inches(0.42), label.upper(),
             size=T.kpi_label, bold=True, color=P.grey, anchor=MSO_ANCHOR.TOP)
    vsize = value_size or T.kpi_value
    runs = [value_prefix] if value_prefix else []
    runs.append(Run(value, size=vsize, bold=True, color=P.ink))
    value_h = Emu(int(vsize * 1.45))
    add_text(slide, ctx, x + pad, y + Inches(0.62), w - 2 * pad, value_h, runs, anchor=MSO_ANCHOR.TOP)
    if sub:
        sub_y = y + Inches(0.62) + value_h + Inches(0.05)
        add_text(slide, ctx, x + pad, sub_y, w - 2 * pad, max(y + h - sub_y - Inches(0.1), Inches(0.3)),
                 list(sub), size=T.small, color=P.grey, space_after=Pt(2))


def caveat_box(
    slide: Slide, ctx: RenderContext, x: int, y: int, w: int, h: int, lead: str, text: str, *, name: str | None = None,
) -> None:
    """Amber methodology / caveat box. Visible on-slide, never only in notes."""
    P, T = ctx.P, ctx.T
    add_rect(slide, x, y, w, h, fill=P.amber_pale, name=name or f"Caveat: {lead}")
    add_rect(slide, x, y, Inches(0.06), h, fill=P.amber)
    add_text(slide, ctx, x + Inches(0.2), y, w - Inches(0.3), h,
             [[Run(f"{lead}  ", bold=True, color=P.ink), Run(text, color=P.grey_dark)]],
             size=T.small, anchor=MSO_ANCHOR.MIDDLE, name=name or f"Caveat text: {lead}")


def note_line(slide: Slide, ctx: RenderContext, x: int, y: int, w: int, h: int, text: str, *, italic: bool = False):
    return add_text(slide, ctx, x, y, w, h, text, size=ctx.T.caption, color=ctx.P.grey, italic=italic)


def no_data(slide: Slide, ctx: RenderContext, x: int, y: int, w: int, h: int, message: str = caveats.NO_DATA,
            detail: str | None = None) -> None:
    P, T = ctx.P, ctx.T
    add_rect(slide, x, y, w, h, fill=P.background, line=P.border, name="No data")
    paras: list[Paragraph] = [[Run(message, bold=True, color=P.grey, size=T.body)]]
    if detail:
        paras.append([Run(detail, color=P.grey, size=T.caption)])
    add_text(slide, ctx, x + Inches(0.2), y, w - Inches(0.4), h, paras, align=PP_ALIGN.CENTER,
             anchor=MSO_ANCHOR.MIDDLE)


def warnings_strip(slide: Slide, ctx: RenderContext, section: str, x: int, y: int, w: int, h: int) -> bool:
    """Render backend data warnings targeted at this section. Returns True if drawn."""
    items = ctx.warnings_for(section)
    if not items:
        return False
    text = "  ".join(w.message for w in items[:2])
    caveat_box(slide, ctx, x, y, w, h, "Data note", text, name=f"Data warnings: {section}")
    return True


def evidence_text(ctx: RenderContext, ids: Sequence[str]) -> str:
    if not ids:
        return caveats.REQUIRES_VALIDATION
    return "Evidence: " + "; ".join(ctx.metric_label(i) for i in ids)


def status_colour(ctx: RenderContext, status: str | None) -> RGBColor:
    return {
        "green": ctx.P.green,
        "yellow": ctx.P.yellow,
        "red": ctx.P.red,
    }.get(status or "", ctx.P.border)


# Mirrors BRAVO upload-status board rules: red = no data, yellow = partial data
# (or incomplete rows when configured), green = all expected data present.
STATUS_LABEL = {"green": "Data received", "yellow": "Partial", "red": "No data", "not_expected": "Not expected",
                None: "—"}
