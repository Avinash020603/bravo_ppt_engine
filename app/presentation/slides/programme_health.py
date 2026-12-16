"""Slide 8: programme health and recognition distribution (CXO) / units requiring attention
(Domain Head). RAG colours are used ONLY for actual upload-status categories."""

from __future__ import annotations

from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from app.planning.planner import SlideSpec
from app.presentation import caveats
from app.presentation.formatting import fmt_gini, fmt_int, fmt_pct, truncate
from app.presentation.helpers import (
    STATUS_LABEL, RenderContext, Run, add_rect, add_text, add_title, caveat_box, kpi_card, metric_notes, new_slide,
    note_line, status_colour, warnings_strip, zone_label,
)


def _upload_chips(slide, ctx: RenderContext, x: int, y: int, w: int, counts, period_label: str | None) -> int:
    P, T = ctx.P, ctx.T
    add_text(slide, ctx, x, y, w, Inches(0.25),
             "UPLOAD STATUS" + (f"  ·  {period_label}" if period_label else ""), size=T.caption, bold=True,
             color=P.grey)
    y += Inches(0.3)
    gap = Inches(0.12)
    chip_w = Emu(int((w - 3 * gap) / 4))
    for i, key in enumerate(("green", "yellow", "red", "not_expected")):
        cx = x + i * (chip_w + gap)
        value = getattr(counts, key) if counts else None
        add_rect(slide, cx, y, chip_w, Inches(0.62), fill=P.white, line=P.border, name=f"Upload chip {key}")
        add_rect(slide, cx, y, Inches(0.06), Inches(0.62), fill=status_colour(ctx, key))
        add_text(slide, ctx, cx + Inches(0.14), y + Inches(0.02), chip_w - Inches(0.18), Inches(0.36),
                 fmt_int(value), size=Pt(18), bold=True, color=P.ink)
        add_text(slide, ctx, cx + Inches(0.14), y + Inches(0.36), chip_w - Inches(0.18), Inches(0.24),
                 STATUS_LABEL[key], size=T.caption, color=P.grey)
    return y + Inches(0.75)


LINE_H = Inches(0.215)   # one 10.5 pt line at 0.95 spacing


def _exception_list(slide, ctx: RenderContext, x: int, y: int, w: int, h: int, heading: str,
                    items: list[tuple[str | None, str, str]]):
    """Heading plus one-line items (status, label, detail). Items are truncated to one line and the list is
    capped to the space available, with '+n more', so nothing can overflow into the caveat band."""
    P, T = ctx.P, ctx.T
    heading_h = Inches(0.48) if len(heading) > int(w / Inches(1) * 14) else Inches(0.28)
    add_text(slide, ctx, x, y, w, heading_h, heading, size=T.small, bold=True, color=P.ink)
    budget = int(w / Inches(1) * 13.5)            # ~characters per line at 10.5 pt
    capacity = max(1, int((h - heading_h) / LINE_H))
    if not items:
        add_text(slide, ctx, x, y + heading_h, w, LINE_H, "None reported", size=T.small, color=P.grey)
        return
    shown = items if len(items) <= capacity else items[: capacity - 1]
    paras = []
    for status, label, detail in shown:
        runs = [Run("● ", color=status_colour(ctx, status))] if status else []
        room = budget - (2 if status else 0)
        lbl = truncate(label, max(20, room - (len(detail) + 2 if detail else 0)))   # the name matters most
        runs.append(Run(lbl, bold=True, color=P.ink))
        if detail and room - len(lbl) - 2 >= 5:
            runs.append(Run("  " + truncate(detail, room - len(lbl) - 2), color=P.grey_dark))
        paras.append(runs)
    if len(shown) < len(items):
        paras.append([Run(f"+{len(items) - len(shown)} more (see speaker notes)", color=P.grey)])
    add_text(slide, ctx, x, y + heading_h, w, h - heading_h, paras, size=T.small, line_spacing=0.95)


def render(ctx: RenderContext, spec: SlideSpec):
    P, G, T = ctx.P, ctx.G, ctx.T
    p = ctx.payload
    ph, cc = p.programme_health, p.concentration
    slide = new_slide(ctx)
    add_title(slide, ctx, spec.title, spec.subtitle)
    # Any participation % on this slide requires the full headcount disclaimer (bottom band);
    # backend warnings then sit directly above it.
    band_y = Inches(6.22)  # top of the lowest free caveat band
    if ph.low_participation_orgs:
        caveat_box(slide, ctx, G.margin_x, band_y, G.content_width, Inches(0.45), "* Indicative",
                   caveats.HEADCOUNT_DISCLAIMER, name="Headcount disclaimer")
        band_y -= Inches(0.54)
    if warnings_strip(slide, ctx, "programme_health", G.margin_x, band_y, G.content_width, Inches(0.45)):
        band_y -= Inches(0.54)
    bottom = band_y + Inches(0.42)  # content may run to just above the next occupied band

    top = G.content_top
    lw = Inches(6.1)
    # ---------------- left zone: reliability / exceptions -----------------
    y = zone_label(slide, ctx, G.margin_x, top, lw, spec.options.get("zone_left", "Programme reliability"))
    card_w = Emu(int((lw - Inches(0.2)) / 2))
    kpi_card(slide, ctx, G.margin_x, y, card_w, Inches(1.2), "Data completeness", fmt_pct(ph.data_completeness_pct),
             value_size=Pt(26))
    kpi_card(slide, ctx, G.margin_x + card_w + Inches(0.2), y, card_w, Inches(1.2), "Incomplete Bravos",
             fmt_int(ph.incomplete_bravos), value_size=Pt(26))
    y += Inches(1.35)
    y = _upload_chips(slide, ctx, G.margin_x, y, lw, ph.upload_status_counts, ph.upload_status_period_label)

    foot = []
    if ph.unassigned_note:
        foot.append(ph.unassigned_note)
    elif ph.unassigned_bravos:   # zero needs no note; null stays unmentioned
        foot.append(f"{ph.unassigned_bravos:,} Bravos have no organisation assigned.")
    foot_h = Inches(0.32) if foot else 0
    list_h = bottom - y - foot_h - Inches(0.05)

    missing_heading = "Missing or partial data"
    if ph.units_missing_data is not None:
        missing_heading += f" ({ph.units_missing_data} with no data)"
    missing = [(o.status, o.label, o.note or "") for o in ph.missing_data_orgs]
    low = [(None, o.label, f"{fmt_pct(o.giver_participation_pct)}*") for o in ph.low_participation_orgs]
    for o in ph.missing_data_orgs:
        ctx.notes.append(f"Data exception: {o.label} ({o.level}) — {STATUS_LABEL.get(o.status, '—')}. {o.note or ''}")
    for o in ph.low_participation_orgs:
        ctx.notes.append(f"Low participation: {o.label} ({o.level}) — {fmt_pct(o.giver_participation_pct)} (indicative)")

    if ctx.is_domain or ph.low_participation_orgs:
        half = Emu(int((lw - Inches(0.25)) / 2))
        _exception_list(slide, ctx, G.margin_x, y, half, list_h, missing_heading, missing)
        heading = ph.low_participation_threshold_label or "Low participation"
        _exception_list(slide, ctx, G.margin_x + half + Inches(0.25), y, half, list_h, heading, low)
    else:
        _exception_list(slide, ctx, G.margin_x, y, lw, list_h, missing_heading, missing)

    if foot:
        note_line(slide, ctx, G.margin_x, bottom - foot_h, lw, foot_h, " ".join(foot))

    # ---------------- right zone: distribution -----------------
    rx = G.margin_x + lw + Inches(0.45)
    rw = G.right - rx
    y = zone_label(slide, ctx, rx, top, rw, spec.options.get("zone_right", "Recognition distribution"))
    measures = [
        ("Top-10 giver share", fmt_pct(cc.top_10_giver_share_pct), cc.top_10_giver_share_context),
        ("Top 10% recipient share", fmt_pct(cc.top_10pct_recipient_share_pct), cc.top_10pct_recipient_share_context),
        ("Recipient Gini (0–1)", fmt_gini(cc.recipient_gini), cc.recipient_gini_context),
    ]
    row_h = Inches(0.82)
    for label, value, context in measures:
        add_text(slide, ctx, rx, y, Inches(1.55), row_h, value, size=Pt(26), bold=True,
                 color=P.ink if context else P.grey, anchor=MSO_ANCHOR.MIDDLE)
        detail = [[Run(label, bold=True, color=P.ink, size=T.small)]]
        detail.append([Run(f"{context.period_label} · {context.population_description}" if context
                           else "Not available for this period", color=P.grey, size=T.caption)])
        add_text(slide, ctx, rx + Inches(1.6), y, rw - Inches(1.6), row_h, detail, anchor=MSO_ANCHOR.MIDDLE,
                 space_after=Pt(1))
        y += row_h + Inches(0.05)

    ci = ph.culture_index
    if ci is not None:
        add_rect(slide, rx, y + Inches(0.05), rw, Inches(0.95), fill=P.amber_pale, name="Culture index")
        add_text(slide, ctx, rx + Inches(0.15), y + Inches(0.05), Inches(1.4), Inches(0.95),
                 fmt_pct(ci.value, 1).rstrip("%") if ci.value is not None else "—", size=Pt(24), bold=True,
                 color=P.ink, anchor=MSO_ANCHOR.MIDDLE)
        add_text(slide, ctx, rx + Inches(1.6), y + Inches(0.05), rw - Inches(1.7), Inches(0.95),
                 [[Run("Culture index (indicative, 0–100)", bold=True, color=P.ink, size=T.small)],
                  [Run(f"{ci.window_label}. {caveats.CULTURE_INDEX_NOTE}", color=P.grey_dark, size=T.caption)]],
                 anchor=MSO_ANCHOR.MIDDLE, space_after=Pt(1))
        y += Inches(1.1)
    note_line(slide, ctx, rx, max(y + Inches(0.05), bottom - Inches(0.5)), rw, Inches(0.45),
              caveats.CONCENTRATION_NOTE)

    ctx.notes.extend(metric_notes(ctx, ["data_completeness_pct", "upload_status", "top_10_giver_share",
                                        "top_10pct_recipient_share", "recipient_gini", "culture_index",
                                        "low_participation_units"]))
    ctx.notes.append("Only upload status uses green/yellow/red. Concentration measures carry no status colour.")
    return slide
