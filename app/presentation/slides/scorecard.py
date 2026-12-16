"""Slide 4: organisation scorecard (domains for CXO; businesses/units for Domain Head).
Also used for the full-scorecard appendix."""

from __future__ import annotations

from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.formatting import fmt_change, fmt_int, fmt_pct, truncate
from app.presentation.helpers import (
    STATUS_LABEL, RenderContext, add_title, caveat_box, metric_notes, new_slide, no_data, note_line,
    status_colour, warnings_strip,
)
from app.presentation.tables import CellStyle, Column, data_table
from app.schemas.request import ScorecardRow

LEVEL_HEADER = {"domain": "Domain", "business": "Business", "unit": "Unit"}


def ordered_rows(rows: list[ScorecardRow]) -> list[ScorecardRow]:
    """Backend display_priority first (stable), unprioritised rows after in supplied order."""
    return sorted(rows, key=lambda r: (r.display_priority is None, r.display_priority or 0))


def render(ctx: RenderContext, spec: SlideSpec):
    P, G = ctx.P, ctx.G
    p = ctx.payload
    sc = p.organisation_scorecard
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)

    appendix = spec.kind == "appendix_scorecard"
    max_rows = spec.options.get("max_rows", 8)
    rows = ordered_rows(sc.rows)
    shown = rows[:max_rows]
    hidden_here = len(rows) - len(shown)

    basis = {"given": "given", "received": "received", "total": "total"}[sc.change_basis]
    columns = [
        Column(LEVEL_HEADER[sc.row_level], 2.2, PP_ALIGN.LEFT),
        Column("Bravos given", 1.0),
        Column("Bravos received", 1.05),
        Column("Unique givers", 1.0),
        Column("Unique recipients", 1.1),
        Column(f"QoQ change ({basis})", 1.05),
        Column("Giver part. %*", 1.05),
        Column("Data complete", 1.05),
        Column("Upload status", 1.25, PP_ALIGN.LEFT),
        Column("Attention flags", 1.38, PP_ALIGN.LEFT),
    ]
    body = []
    for r in shown:
        # Every cell is kept to one line: PowerPoint grows table rows to fit wrapped text, which would push
        # the table into the caveat band. Full text stays in the backend data; flags are short by contract.
        body.append([
            CellStyle(truncate(r.label, 30), bold=True),
            CellStyle(fmt_int(r.bravos_given)),
            CellStyle(fmt_int(r.bravos_received)),
            CellStyle(fmt_int(r.unique_givers)),
            CellStyle(fmt_int(r.unique_recipients)),
            CellStyle(fmt_change(r.change_qoq_pct)),
            CellStyle(fmt_pct(r.giver_participation_pct)),
            CellStyle(fmt_pct(r.data_completeness_pct)),
            CellStyle(STATUS_LABEL.get(r.upload_status, "—"),
                      marker=status_colour(ctx, r.upload_status) if r.upload_status else None),
            CellStyle(truncate(r.attention_flags[0] + (f" +{len(r.attention_flags) - 1}"
                                                      if len(r.attention_flags) > 1 else ""), 18)
                      if r.attention_flags else "—", color=P.grey_dark),
        ])

    top = G.content_top - Inches(0.05)
    # Few rows get taller rows (up to 0.55 in) so the table fills the slide calmly.
    row_h = 0.28 if appendix else (min(0.55, 3.2 / len(body)) if body else 0.4)
    font = Pt(9.5) if appendix else Pt(10.5)
    if body:
        data_table(slide, ctx, G.margin_x, top, columns, body, row_height=row_h, header_height=0.5,
                   font_size=font, header_size=Pt(9.5), name="Scorecard table")
        table_bottom = top + Inches(0.5) + Inches(row_h) * len(body)
    else:
        no_data(slide, ctx, G.margin_x, top, G.content_width, Inches(3.0))
        table_bottom = top + Inches(3.0)

    notes = []
    if hidden_here:
        where = " — see appendix" if (p.presentation.include_appendix and not appendix) else ""
        notes.append(f"{hidden_here} further {LEVEL_HEADER[sc.row_level].lower()} row(s) not shown{where}.")
    if sc.omitted_row_count:
        reason = f" ({sc.omission_reason})" if sc.omission_reason else ""
        notes.append(f"{sc.omitted_row_count} row(s) omitted by the backend{reason}.")
    if sc.unassigned_note:
        notes.append(sc.unassigned_note)
    if any(len(r.attention_flags) > 1 for r in shown):
        notes.append("“+n” = further attention flags (listed in the speaker notes).")
    notes.append("Rows are not ranked by any composite score. Totals may not sum to the overall figure.")
    ctx.notes.extend(f"{r.label}: {'; '.join(r.attention_flags)}" for r in shown if r.attention_flags)
    note_line(slide, ctx, G.margin_x, table_bottom + Inches(0.08), G.content_width, Inches(0.32), "  ".join(notes))

    caveat_box(slide, ctx, G.margin_x, Inches(6.22), G.content_width, Inches(0.45), "* Indicative",
               caveats.HEADCOUNT_DISCLAIMER, name="Headcount disclaimer")
    warnings_strip(slide, ctx, "scorecard", G.margin_x, Inches(5.68), G.content_width, Inches(0.45))

    ctx.notes.extend(metric_notes(ctx, ["giver_participation_pct", "data_completeness_pct", "upload_status",
                                        "domain_change_qoq", "org_change_qoq"]))
    ctx.notes.append("Upload status uses BRAVO upload-board rules: green = data received, yellow = partial, "
                     "red = no data. Other columns carry no colour because no targets are defined.")
    return slide
