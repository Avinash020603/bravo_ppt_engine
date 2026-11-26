"""Native PowerPoint tables with a clean, borderless consulting style."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

from lxml import etree
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.slide import Slide
from pptx.util import Emu, Inches, Pt

from app.presentation.helpers import RenderContext

NO_STYLE_NO_GRID = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"


@dataclass
class Column:
    header: str
    width: float  # inches
    align: PP_ALIGN = PP_ALIGN.RIGHT


@dataclass
class CellStyle:
    text: str
    bold: bool = False
    color: RGBColor | None = None
    marker: RGBColor | None = None  # coloured dot prefix (upload status only)


def _set_border(cell, edge: str, color: RGBColor | None, width: Pt = Pt(0.75)) -> None:
    """Set one cell edge (L/R/T/B). Inserted before fill elements to keep schema order."""
    tcPr = cell._tc.get_or_add_tcPr()
    tag = qn(f"a:ln{edge}")
    for old in tcPr.findall(tag):
        tcPr.remove(old)
    ln = etree.SubElement(tcPr, tag)
    if color is None:
        ln.set("w", "0")
        etree.SubElement(ln, qn("a:noFill"))
    else:
        ln.set("w", str(int(width)))
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        fill = etree.SubElement(ln, qn("a:solidFill"))
        clr = etree.SubElement(fill, qn("a:srgbClr"))
        clr.set("val", str(color))
        dash = etree.SubElement(ln, qn("a:prstDash"))
        dash.set("val", "solid")
    # schema order: lnL, lnR, lnT, lnB, (lnTlToBr, lnBlToTr), cell3D, fill..., headers, extLst
    order = ["lnL", "lnR", "lnT", "lnB"]
    tcPr.remove(ln)
    pos = 0
    for child in list(tcPr):
        local = etree.QName(child).localname
        if local in order and order.index(local) < order.index(f"ln{edge}"):
            pos = list(tcPr).index(child) + 1
    tcPr.insert(pos, ln)


def _write_cell(cell, ctx: RenderContext, value: CellStyle, *, size: Pt, align, header: bool, fill: RGBColor):
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill
    cell.margin_left = cell.margin_right = Inches(0.08)
    cell.margin_top = cell.margin_bottom = Inches(0.03)
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    if value.marker is not None:
        dot = p.add_run()
        dot.text = "● "
        dot.font.size = size
        dot.font.color.rgb = value.marker
        dot.font.name = ctx.T.font
    run = p.add_run()
    run.text = value.text
    run.font.name = ctx.T.font
    run.font.size = size
    run.font.bold = value.bold or header
    run.font.color.rgb = value.color or (ctx.P.white if header else ctx.P.ink)


def data_table(
    slide: Slide,
    ctx: RenderContext,
    x: int, y: int,
    columns: Sequence[Column],
    rows: Sequence[Sequence[CellStyle]],
    *,
    row_height: float = 0.42,
    header_height: float = 0.5,
    font_size: Pt = Pt(11),
    header_size: Pt = Pt(10),
    zebra: bool = True,
    name: str | None = None,
):
    n_rows = len(rows) + 1
    width = Emu(sum(Inches(c.width) for c in columns))
    height = Emu(Inches(header_height) + Inches(row_height) * len(rows))
    gf = slide.shapes.add_table(n_rows, len(columns), x, y, width, height)
    if name:
        gf.name = name
    tbl = gf.table
    tbl.first_row = True
    tbl.horz_banding = False
    style = gf._element.graphic.graphicData.tbl.tblPr.find(qn("a:tableStyleId"))
    if style is not None:
        style.text = NO_STYLE_NO_GRID
    for i, col in enumerate(columns):
        tbl.columns[i].width = Inches(col.width)
    tbl.rows[0].height = Inches(header_height)
    for r in range(1, n_rows):
        tbl.rows[r].height = Inches(row_height)

    for c, col in enumerate(columns):
        cell = tbl.cell(0, c)
        _write_cell(cell, ctx, CellStyle(col.header), size=header_size, align=col.align, header=True, fill=ctx.P.navy)
        for edge in "LRT":
            _set_border(cell, edge, None)
        _set_border(cell, "B", None)
    for r, row in enumerate(rows, start=1):
        fill = ctx.P.background if (zebra and r % 2 == 0) else ctx.P.white
        for c, col in enumerate(columns):
            cell = tbl.cell(r, c)
            _write_cell(cell, ctx, row[c], size=font_size, align=col.align, header=False, fill=fill)
            for edge in "LRT":
                _set_border(cell, edge, None)
            _set_border(cell, "B", ctx.P.border)
    return gf


def text_cell(text: str, **kw) -> CellStyle:
    return CellStyle(text, **kw)


Formatter = Callable[[object], str]
