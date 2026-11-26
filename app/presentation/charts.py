"""Native, editable PowerPoint charts (no images). ``None`` values become empty cells, not zeros."""

from __future__ import annotations

from typing import Sequence

from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION
from pptx.slide import Slide
from pptx.util import Pt

from app.presentation.helpers import RenderContext


def _style_common(chart, ctx: RenderContext, *, legend: bool) -> None:
    chart.has_title = False
    chart.font.name = ctx.T.font
    chart.font.size = Pt(10)
    chart.font.color.rgb = ctx.P.grey_dark
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(10)
        chart.legend.font.color.rgb = ctx.P.grey_dark


def _style_value_axis(axis, ctx: RenderContext, *, visible: bool, number_format: str) -> None:
    axis.visible = visible
    axis.has_major_gridlines = visible
    if visible:
        axis.major_gridlines.format.line.color.rgb = ctx.P.border
        axis.major_gridlines.format.line.width = Pt(0.5)
        axis.tick_labels.font.size = Pt(9)
        axis.tick_labels.font.color.rgb = ctx.P.grey
        axis.tick_labels.number_format = number_format
        axis.tick_labels.number_format_is_linked = False
    axis.format.line.fill.background()
    axis.minimum_scale = 0


def _style_category_axis(axis, ctx: RenderContext, size: Pt = Pt(10)) -> None:
    axis.tick_labels.font.size = size
    axis.tick_labels.font.color.rgb = ctx.P.grey_dark
    axis.format.line.color.rgb = ctx.P.border
    axis.has_major_gridlines = False
    axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW


def column_chart(
    slide: Slide,
    ctx: RenderContext,
    x: int, y: int, w: int, h: int,
    categories: Sequence[str],
    values: Sequence[float | None],
    *,
    series_name: str = "Bravos",
    highlight: set[int] = frozenset(),
    incomplete: set[int] = frozenset(),
    number_format: str = "#,##0",
    show_value_axis: bool = False,
    label_size: Pt = Pt(9.5),
    category_size: Pt = Pt(10),
    gap_width: int = 55,
    name: str | None = None,
):
    """Single-series column chart. Highlighted points use the primary blue; others a lighter
    blue; incomplete periods a pale fill with a dashed outline."""
    data = CategoryChartData(number_format=number_format)
    data.categories = list(categories)
    data.add_series(series_name, list(values), number_format=number_format)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, x, y, w, h, data)
    if name:
        gf.name = name
    chart = gf.chart
    _style_common(chart, ctx, legend=False)
    plot = chart.plots[0]
    plot.gap_width = gap_width
    plot.vary_by_categories = False
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = number_format
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = label_size
    dl.font.color.rgb = ctx.P.grey_dark
    series = plot.series[0]
    base = ctx.P.blue_light if highlight else ctx.P.blue
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = base
    series.format.line.fill.background()
    for i in range(len(categories)):
        if i in incomplete:
            pt = series.points[i]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = ctx.P.blue_pale
            pt.format.line.color.rgb = ctx.P.blue
            pt.format.line.width = Pt(1)
            pt.format.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        elif i in highlight:
            pt = series.points[i]
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = ctx.P.blue
    _style_value_axis(chart.value_axis, ctx, visible=show_value_axis, number_format=number_format)
    _style_category_axis(chart.category_axis, ctx, category_size)
    return gf


def bar_chart(
    slide: Slide,
    ctx: RenderContext,
    x: int, y: int, w: int, h: int,
    categories: Sequence[str],
    series: Sequence[tuple[str, Sequence[float | None], RGBColor]],
    *,
    number_format: str = "#,##0",
    custom_labels: Sequence[Sequence[str]] | None = None,
    legend: bool | None = None,
    gap_width: int = 45,
    overlap: int = -10,
    label_size: Pt = Pt(10),
    category_size: Pt = Pt(10.5),
    max_value: float | None = None,
    name: str | None = None,
):
    """Horizontal bar chart, first category at the top. ``custom_labels[s][i]`` overrides the
    data label text (still editable in PowerPoint)."""
    data = CategoryChartData(number_format=number_format)
    data.categories = list(categories)
    for s_name, s_values, _ in series:
        data.add_series(s_name, list(s_values), number_format=number_format)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, x, y, w, h, data)
    if name:
        gf.name = name
    chart = gf.chart
    _style_common(chart, ctx, legend=(len(series) > 1) if legend is None else legend)
    plot = chart.plots[0]
    plot.gap_width = gap_width
    plot.overlap = overlap if len(series) > 1 else 0
    plot.vary_by_categories = False
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = number_format
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = label_size
    dl.font.color.rgb = ctx.P.grey_dark
    for s_idx, (_, s_values, colour) in enumerate(series):
        s = plot.series[s_idx]
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = colour
        s.format.line.fill.background()
        if custom_labels:
            for i, text in enumerate(custom_labels[s_idx]):
                if s_values[i] is None:
                    continue
                lbl = s.points[i].data_label
                lbl.position = XL_LABEL_POSITION.OUTSIDE_END
                tf = lbl.text_frame
                tf.text = text
                for p in tf.paragraphs:
                    for r in p.runs:
                        r.font.size = label_size
                        r.font.color.rgb = ctx.P.grey_dark
                        r.font.name = ctx.T.font
    va = chart.value_axis
    _style_value_axis(va, ctx, visible=False, number_format=number_format)
    if max_value is not None:
        va.maximum_scale = max_value
    ca = chart.category_axis
    _style_category_axis(ca, ctx, category_size)
    ca.reverse_order = True
    ca.format.line.fill.background()
    return gf
