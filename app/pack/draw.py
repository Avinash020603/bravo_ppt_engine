"""Drawing primitives for the Executive Pack deck, in the design's own units.

The design is drawn on a 1920 × 1080 px canvas; the slide is 13.333 × 7.5 in, so 1 px = 6350 EMU and a font size of
N px is N / 2 pt. Everything stays native and editable: text boxes, shapes, tables and charts (no images).
"""
from __future__ import annotations

import math
from typing import Sequence

from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Pt

from app.presentation.tables import _set_border

W, H = 1920, 1080
LEFT, RIGHT = 128, 1792
WIDTH = RIGHT - LEFT
HEAD_FONT = "Segoe UI Semibold"
BODY_FONT = "Segoe UI"


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h.lstrip("#"))


C = {k: rgb(v) for k, v in {
    "bg": "F6F7FA", "card": "FCFCFD", "ink": "121A33", "body": "3B4358", "muted": "5E677C", "line": "D8DDE8",
    "navy": "1D3A8F", "navy_soft": "E7ECF8", "navy_mid": "AEBDE3", "gold": "F2A20C", "dark": "0F1730",
    "on_dark": "F2F4FA", "on_dark_soft": "B9C3DE", "accent_line": "3A5AB0",
    "ok": "1E7A4C", "ok_soft": "DFF1E7", "warn": "8F5400", "warn_soft": "FCEBCB", "warn_bar": "C27A0E",
    "bad": "A8352F", "bad_soft": "F9E1DF", "none": "5E677C", "none_soft": "E9ECF2", "grid": "E3E7EF",
}.items()}

STATUS = {  # word, text colour, fill: status is always a word, never colour alone
    "ok": ("On target", C["ok"], C["ok_soft"]),
    "close": ("Close", C["warn"], C["warn_soft"]),
    "off": ("Off target", C["bad"], C["bad_soft"]),
    "none": ("No target", C["none"], C["none_soft"]),
}


def px(v: float) -> Emu:
    return Emu(int(round(v * 6350)))


def fpt(size_px: float) -> Pt:
    return Pt(size_px / 2)


def lines_needed(text: str, size_px: float, width_px: float, bold: bool = False) -> int:
    """Rough line count for wrapped text (average glyph width ≈ 0.45 em, 0.48 em bold, Segoe UI)."""
    per_line = max(1, int(width_px / (size_px * (0.48 if bold else 0.45))))
    words, n, cur = text.split(), 1, 0
    for w in words:
        add = len(w) + (1 if cur else 0)
        if cur + add > per_line and cur:
            n, cur = n + 1, len(w)
        else:
            cur += add
    return n


def text(slide, x, y, w, h, content: str | Sequence[tuple[str, dict]], *, size=28, color="body", bold=False,
         font=BODY_FONT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.15, name=None):
    """A text box. `content` is plain text (\\n = new paragraph) or runs [(text, {size, color, bold, font})]."""
    box = slide.shapes.add_textbox(px(x), px(y), px(w), px(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    paragraphs = [[(p, {})] for p in content.split("\n")] if isinstance(content, str) else [list(content)]
    for i, runs in enumerate(paragraphs):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.line_spacing = spacing
        for t, style in runs:
            r = para.add_run()
            r.text = t
            f = r.font
            f.size = fpt(style.get("size", size))
            f.bold = style.get("bold", bold)
            f.name = style.get("font", font)
            col = style.get("color", color)
            f.color.rgb = C[col] if isinstance(col, str) else col
    return box


def rect(slide, x, y, w, h, fill: str | RGBColor | None, *, line: str | None = None, line_px=2, radius=0, name=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
                                   px(x), px(y), px(w), px(h))
    if radius:
        shape.adjustments[0] = min(0.5, radius / max(1, min(w, h)))
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = C[fill] if isinstance(fill, str) else fill
    if line:
        shape.line.color.rgb = C[line]
        shape.line.width = fpt(line_px)
    else:
        shape.line.fill.background()
    shape.shadow.inherit = False
    if name:
        shape.name = name
    return shape


def pill(slide, x, y, status: str, label: str | None = None, size=24) -> int:
    """A status pill (word + colour). Returns its width in px."""
    word, fg, bg = STATUS[status]
    t = label or word
    w = int(len(t) * size * 0.58) + 40
    h = int(size * 1.7)
    shape = rect(slide, x, y, w, h, bg, radius=h / 2, name=f"Status: {t}")
    tf = shape.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = t
    r.font.size, r.font.bold, r.font.name, r.font.color.rgb = fpt(size), True, BODY_FONT, fg
    return w


def card(slide, x, y, w, h, label: str, value: str, note: str = "", *, hero=False, value_size=56, slim=False):
    rect(slide, x, y, w, h, "navy_soft" if hero else "card", line=None if hero else "line", radius=16,
         name=f"Card: {label}")
    pad = 28 if slim else 32
    top = y + (18 if slim else 28)
    text(slide, x + pad, top, w - 2 * pad, 34, label, size=24, color="muted", bold=True, name="Card label")
    vy = top + 36
    vh = int(value_size * 1.25)
    size = value_size
    while size > 28 and lines_needed(value, size, w - 2 * pad, bold=True) > 1:   # long names shrink to fit
        size -= 4
    text(slide, x + pad, vy, w - 2 * pad, vh, value, size=size, color="ink", font=HEAD_FONT, bold=True,
         anchor=MSO_ANCHOR.MIDDLE, name="Card value")
    if note:
        text(slide, x + pad, vy + vh + 2, w - 2 * pad, max(30, y + h - (vy + vh) - 12), note, size=22, color="body",
             name="Card note")


def head(slide, eyebrow: str, title: str, lede: str = "", *, dark=False) -> int:
    """Eyebrow, title (one or two lines) and an optional lede. Returns the y where content can start."""
    text(slide, LEFT, 104, WIDTH, 34, eyebrow.upper(), size=24, bold=True, color="gold" if dark else "navy",
         name="Eyebrow")
    n = min(2, lines_needed(title, 52, WIDTH, bold=True))
    th = int(52 * 1.18 * n)
    text(slide, LEFT, 146, WIDTH, th, title, size=52, bold=True, font=HEAD_FONT,
         color="on_dark" if dark else "ink", spacing=1.05, name="Title")
    y = 146 + th + 10
    if lede:
        text(slide, LEFT, y, WIDTH, 40, lede, size=26, color="muted", name="Lede")
        y += 44
    return y + 28


def footer(slide, left: str, number: int, *, dark=False):
    col = "on_dark_soft" if dark else "muted"
    text(slide, LEFT, 1004, 1300, 32, left, size=20, color=col, name="Footer")
    text(slide, RIGHT - 200, 1004, 200, 32, str(number), size=20, color=col, align=PP_ALIGN.RIGHT,
         name="Slide number")


def numbered(slide, x, y, w, items: Sequence[str], *, size=26, gap=18, num_color="navy", color="body",
             divider: str | None = None) -> int:
    """A numbered list. Returns the y after the last item."""
    for i, item in enumerate(items, 1):
        if divider:
            rect(slide, x, y, w, 2, divider, name="Divider")
            y += 22
        n_lines = lines_needed(item, size, w - 70)
        h = int(size * 1.3 * n_lines) + 4
        text(slide, x, y, 60, h, str(i), size=size + 2, bold=True, font=HEAD_FONT, color=num_color, name="Number")
        text(slide, x + 70, y, w - 70, h, item, size=size, color=color, name="Item")
        y += h + gap
    return y


def caveat(slide, x, y, w, message: str, size=22) -> int:
    n = lines_needed(message, size, w - 48)
    h = int(size * 1.35 * n) + 28
    rect(slide, x, y, w, h, "warn_soft", radius=12, name="Caveat")
    text(slide, x + 24, y + 14, w - 48, h - 28, message, size=size, color="ink", anchor=MSO_ANCHOR.MIDDLE)
    return y + h


# ---------- tables ----------
def table(slide, x, y, widths: Sequence[int], rows: Sequence[Sequence[dict]], *, row_h=50, size=22, name="Table"):
    """rows[0] is the header. A cell is {text, bold?, color?, fill?, align? ('l'|'r'|'c')}."""
    gf = slide.shapes.add_table(len(rows), len(widths), px(x), px(y), px(sum(widths)), px(row_h * len(rows)))
    gf.name = name
    tbl = gf.table
    tblPr = tbl._tbl.tblPr
    tblPr.set("firstRow", "0")
    tblPr.set("bandRow", "0")
    style = tblPr.find(qn("a:tableStyleId"))
    if style is not None:
        tblPr.remove(style)
    for j, w in enumerate(widths):
        tbl.columns[j].width = px(w)
    for i, row in enumerate(rows):
        tbl.rows[i].height = px(row_h)
        for j, spec in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = px(12)
            cell.margin_top = cell.margin_bottom = px(4)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            fill = spec.get("fill")
            if fill:
                cell.fill.solid()
                cell.fill.fore_color.rgb = C[fill] if isinstance(fill, str) else fill
            else:
                cell.fill.background()
            for edge in ("L", "R", "T"):
                _set_border(cell, edge, None)
            _set_border(cell, "B", C["ink"] if i == 0 else C["line"], Pt(1.5 if i == 0 else 0.75))
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = {"r": PP_ALIGN.RIGHT, "c": PP_ALIGN.CENTER}.get(spec.get("align", "l"), PP_ALIGN.LEFT)
            r = p.add_run()
            r.text = spec.get("text", "")
            r.font.size = fpt(spec.get("size", size))
            r.font.bold = spec.get("bold", i == 0)
            r.font.name = BODY_FONT
            col = spec.get("color", "muted" if i == 0 else "body")
            r.font.color.rgb = C[col] if isinstance(col, str) else col
    return gf


def status_cell(status: str, value: str | None = None, size=22) -> dict:
    word, fg, bg = STATUS[status]
    return {"text": value if value is not None else word, "bold": True, "color": fg, "fill": bg, "align": "c",
            "size": size}


# ---------- charts ----------
CHART_TYPES = {"column": XL_CHART_TYPE.COLUMN_CLUSTERED, "bar": XL_CHART_TYPE.BAR_CLUSTERED,
               "stacked_bar": XL_CHART_TYPE.BAR_STACKED, "line": XL_CHART_TYPE.LINE_MARKERS}
SERIES_COLOURS = ["navy", "gold", "navy_mid"]


def chart(slide, x, y, w, h, spec) -> None:
    """A native chart from a pack Chart spec: one or more series, optional highlighted categories."""
    fmt = '0.0"%"' if spec.unit == "pct" else ("0" if spec.unit == "score" else "#,##0")
    data = CategoryChartData(number_format=fmt)
    data.categories = list(spec.categories)
    for s in spec.series:
        data.add_series(s.name, [None if v is None or (isinstance(v, float) and math.isnan(v)) else v
                                 for v in s.values])
    gf = slide.shapes.add_chart(CHART_TYPES[spec.kind], px(x), px(y), px(w), px(h), data)
    gf.name = f"Chart: {spec.series[0].name}"
    ch = gf.chart
    ch.has_title = False
    ch.font.size = fpt(20)
    ch.font.name = BODY_FONT
    ch.font.color.rgb = C["body"]
    multi = len(spec.series) > 1
    ch.has_legend = multi
    if multi:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        ch.legend.font.size = fpt(20)

    va, ca = ch.value_axis, ch.category_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = C["grid"]
    va.format.line.fill.background()
    va.major_tick_mark = XL_TICK_MARK.NONE
    va.tick_labels.font.size = fpt(18)
    va.tick_labels.font.color.rgb = C["muted"]
    va.tick_labels.number_format = fmt
    va.tick_labels.number_format_is_linked = False
    if spec.unit in ("pct", "score"):
        va.minimum_scale = 0
    ca.format.line.color.rgb = C["line"]
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.tick_labels.font.size = fpt(18 if len(spec.categories) > 8 else 20)
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    if spec.kind in ("bar", "stacked_bar"):
        ca.reverse_order = True      # first category on top

    plot = ch.plots[0]
    if spec.kind != "line":
        plot.gap_width = 55
        if spec.kind == "stacked_bar":
            plot.overlap = 100
        elif multi:
            plot.overlap = -10
    for i, ser in enumerate(plot.series):
        colour = C[SERIES_COLOURS[i % len(SERIES_COLOURS)]]
        if spec.kind == "stacked_bar" and i == 0:
            colour = C["navy_mid"]                       # the "own domain" part recedes
        elif spec.kind == "stacked_bar" and i == 1:
            colour = C["navy"]
        if spec.kind == "line":
            ser.format.line.color.rgb = colour
            ser.format.line.width = fpt(5)
            ser.smooth = False
            ser.marker.format.fill.solid()
            ser.marker.format.fill.fore_color.rgb = colour
            ser.marker.format.line.color.rgb = colour
        else:
            ser.format.fill.solid()
            ser.format.fill.fore_color.rgb = colour
            if not multi and spec.highlight:
                ser.format.fill.fore_color.rgb = C["navy_mid"]
                for idx in spec.highlight:
                    if 0 <= idx < len(spec.categories):
                        pt_ = ser.points[idx]
                        pt_.format.fill.solid()
                        pt_.format.fill.fore_color.rgb = C["navy"]

    if spec.kind != "stacked_bar" and len(spec.categories) <= 16:
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.font.size = fpt(18)
        dl.font.color.rgb = C["ink"]
        dl.number_format = fmt
        dl.number_format_is_linked = False
        dl.position = XL_LABEL_POSITION.ABOVE if spec.kind == "line" else XL_LABEL_POSITION.OUTSIDE_END
