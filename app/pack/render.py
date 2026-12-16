"""The Executive Pack deck: one function per slide, in the order of the design.

Cover · At a glance · Scorecard · Momentum · Domains compared · Participation · Who is being missed · Collaboration ·
Company values · Culture and fairness · Watch-outs and wins · Recommended actions · Definitions and data notes.
A section the portal leaves out (None or empty) leaves its slide out. Deterministic, no network access.
"""
from __future__ import annotations

import io

from pptx import Presentation

from app import __version__
from app.pack import draw as d
from app.pack.draw import C, LEFT, RIGHT, WIDTH
from app.pack.schema import ChartSlide, PackDeck

BOTTOM = 960          # content stays above the footer


class _Deck:
    def __init__(self, deck: PackDeck):
        self.deck = deck
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = d.px(d.W), d.px(d.H)
        m = deck.meta
        self.foot = f"{m.entity} · {m.period} · {m.confidentiality}"

    def slide(self, bg: str = "bg"):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = C[bg]
        return s

    def number(self) -> int:
        return len(self.prs.slides)

    def notes(self, s, lines: list[str]):
        s.notes_slide.notes_text_frame.text = "\n".join(x for x in lines if x)


# ---------- slides ----------
def cover(k: _Deck):
    m = k.deck.meta
    s = k.slide("dark")
    d.rect(s, LEFT, 330, 120, 10, "gold", name="Accent")
    d.text(s, LEFT, 372, WIDTH, 36, "BRAVO RECOGNITION · EXECUTIVE PACK", size=24, bold=True, color="gold")
    title = f"{m.period} recognition review"
    n = d.lines_needed(title, 88, WIDTH, bold=True)
    d.text(s, LEFT, 420, WIDTH, int(88 * 1.12 * n), title, size=88, bold=True, font=d.HEAD_FONT, color="on_dark",
           spacing=1.0, name="Title")
    y = 420 + int(88 * 1.12 * n) + 28
    d.text(s, LEFT, y, WIDTH, 56, f"{m.entity} · {m.months}", size=40, font=d.HEAD_FONT, bold=True, color="on_dark")
    d.text(s, LEFT, y + 76, WIDTH, 80, f"Figures cover Bravos up to {m.data_until}. Prepared {m.generated} by the "
           f"BRAVO portal.\n{m.version_note}", size=26, color="on_dark_soft")
    d.text(s, LEFT, 1004, 1300, 32, m.confidentiality, size=20, color="on_dark_soft")
    d.text(s, RIGHT - 200, 1004, 200, 32, "BRAVO", size=20, bold=True, color="on_dark_soft",
           align=d.PP_ALIGN.RIGHT)


def glance(k: _Deck):
    g, m = k.deck.glance, k.deck.meta
    s = k.slide()
    y = d.head(s, "At a glance", f"{m.period} in one page")
    n = d.lines_needed(g.headline, 38, WIDTH - 40, bold=True)
    hh = int(38 * 1.3 * n)
    d.rect(s, LEFT, y, 8, hh, "gold", name="Headline bar")
    d.text(s, LEFT + 32, y, WIDTH - 32, hh, g.headline, size=38, bold=True, font=d.HEAD_FONT, color="ink",
           spacing=1.1, name="Headline")
    y += hh + 32
    pills_h = 60
    rows = (len(g.cards) + 1) // 2
    ch = min(176, int((BOTTOM - y - pills_h - 32 - 24 * (rows - 1)) / rows))
    cw = (WIDTH - 24) // 2
    for i, c in enumerate(g.cards):
        cx = LEFT + (i % 2) * (cw + 24)
        cy = y + (i // 2) * (ch + 24)
        d.card(s, cx, cy, cw, ch, c.label, c.value, c.note, hero=i == 0, value_size=52)
    y += rows * ch + (rows - 1) * 24 + 32
    d.text(s, LEFT, y + 6, 300, 40, "Against targets:", size=24, bold=True, color="ink")
    x = LEFT + 230
    for key in ("ok", "close", "off", "none"):
        n_ = getattr(g.counts, key)
        word = {"ok": "on target", "close": "close", "off": "off target", "none": "no target set"}[key]
        x += d.pill(s, x, y, key, f"{n_} {word}") + 16
    d.footer(s, k.foot, k.number())


def scorecard(k: _Deck):
    rows = k.deck.scorecard
    s = k.slide()
    y = d.head(s, "Scorecard", f"{len(rows)} measures against their targets")
    widths = [380, 190, 190, 230, WIDTH - 990]
    body = [[{"text": "Measure"}, {"text": "This quarter", "align": "r"}, {"text": "Target", "align": "r"},
             {"text": "Status", "align": "c"}, {"text": "What it tells you"}]]
    for r in rows:
        body.append([{"text": r.measure, "bold": True, "color": "ink"}, {"text": r.value, "align": "r", "bold": True,
                                                                          "color": "ink"},
                     {"text": r.target, "align": "r"}, d.status_cell(r.status), {"text": r.meaning}])
    row_h = min(54, int((BOTTOM - y - 70) / len(body)))
    d.table(s, LEFT, y, widths, body, row_h=row_h, size=22, name="Scorecard")
    y += row_h * len(body) + 20
    d.text(s, LEFT, y, WIDTH, 60, [("Status: ", {"bold": True, "color": "ink"}),
                                   ("On target = target met · Close = within the agreed margin · Off target = further "
                                    "away · No target = not set yet (Admin › KPI targets).", {})], size=22,
           color="muted")
    d.footer(s, k.foot, k.number())


def chart_slide(k: _Deck, eyebrow: str, cs: ChartSlide, note: str = ""):
    s = k.slide()
    y = d.head(s, eyebrow, cs.title, cs.lede)
    bottom = BOTTOM
    if note:
        bottom -= 70
    if cs.caveat:
        ch_ = int(22 * 1.35 * d.lines_needed(cs.caveat, 22, WIDTH - 48)) + 28
        bottom -= ch_ + 24
    side_w = 520 if cs.cards else 0
    chart_w = WIDTH - (side_w + 32 if side_w else 0)
    if cs.chart:
        d.rect(s, LEFT, y, chart_w, bottom - y, "card", line="line", radius=16, name="Chart panel")
        d.chart(s, LEFT + 16, y + 16, chart_w - 32, bottom - y - 32, cs.chart)
        if cs.chart.note:
            d.text(s, LEFT + 24, bottom - 40, chart_w - 48, 30, cs.chart.note, size=18, color="muted")
    if cs.cards:
        n = len(cs.cards)
        gap = 20
        h = min(190, int((bottom - y - gap * (n - 1)) / n))
        for i, c in enumerate(cs.cards):
            d.card(s, RIGHT - side_w, y + i * (h + gap), side_w, h, c.label, c.value, c.note, slim=True,
                   value_size=44)
    if cs.caveat:
        d.caveat(s, LEFT, bottom + 24, WIDTH, cs.caveat)
    if note:
        d.text(s, LEFT, BOTTOM - 40, WIDTH, 40, note, size=22, color="muted")
    d.footer(s, k.foot, k.number())


def domains(k: _Deck):
    dm = k.deck.domains
    s = k.slide()
    y = d.head(s, "Domains compared", dm.title,
               "Each cell shows the value, coloured and labelled by its status · On / Close / Off counts at the right")
    n = len(dm.columns)
    label_w, count_w = 270, 190
    col_w = (WIDTH - label_w - count_w) // n
    widths = [label_w, *([col_w] * n), WIDTH - label_w - count_w - col_w * n + count_w]
    hdr = [{"text": "Domain" if k.deck.meta.audience == "cxo" else "Business", "size": 18}]
    hdr += [{"text": c, "align": "c", "size": 18} for c in dm.columns]
    hdr.append({"text": "On / Close / Off", "align": "c", "size": 18})
    body = [hdr]
    for r in dm.rows:
        row = [{"text": r.label, "bold": True, "color": "ink", "size": 20}]
        row += [d.status_cell(c.status, c.value, size=20) for c in r.cells]
        row += [{"text": ""}] * (n - len(r.cells))
        row.append({"text": f"{r.counts.ok} / {r.counts.close} / {r.counts.off}", "align": "c", "bold": True,
                    "color": "ink", "size": 20})
        body.append(row)
    space = BOTTOM - y - (60 if dm.note else 20)
    row_h = max(38, min(64, int(space / len(body))))
    d.table(s, LEFT, y, widths, body, row_h=row_h, name="Domains compared")
    if dm.note:
        d.text(s, LEFT, BOTTOM - 40, WIDTH, 40, dm.note, size=20, color="muted")
    d.footer(s, k.foot, k.number())


def missed(k: _Deck):
    ms = k.deck.missed
    s = k.slide()
    y = d.head(s, "Who is being missed", "Where recognition is not reaching")
    n = len(ms.cards)
    cw = (WIDTH - 24 * (n - 1)) // n
    for i, c in enumerate(ms.cards):
        d.card(s, LEFT + i * (cw + 24), y, cw, 210, c.label, c.value, c.note, value_size=52)
    y += 210 + 32
    if ms.top:
        bh = min(BOTTOM - 60 - y, 84 + sum(int(26 * 1.3 * d.lines_needed(t, 26, WIDTH - 134)) + 22 for t in ms.top)
                 + 24)
        d.rect(s, LEFT, y, WIDTH, bh, "card", line="line", radius=16, name="Most affected")
        d.text(s, LEFT + 32, y + 28, WIDTH - 64, 40, "Most affected", size=28, bold=True, font=d.HEAD_FONT,
               color="ink")
        d.numbered(s, LEFT + 32, y + 84, WIDTH - 64, ms.top, size=26)
    d.text(s, LEFT, BOTTOM - 40, WIDTH, 40, "No names appear in this deck. Named lists are in HR Insights › Deeper "
           "KPIs, for roles allowed to see names.", size=22, color="muted")
    d.footer(s, k.foot, k.number())


def culture(k: _Deck):
    cu = k.deck.culture
    s = k.slide()
    y = d.head(s, "Culture and fairness", f"Recognition culture index: {cu.index} out of 100",
               "Four parts, each scored 0 – 100 over the last 6 months · higher is healthier")
    left_w = 900 if cu.chart else WIDTH
    body = [[{"text": "Part"}, {"text": "Score", "align": "r"}, {"text": "What it measures"}]]
    body += [[{"text": p.name, "bold": True, "color": "ink"}, {"text": p.score, "align": "r", "bold": True,
                                                              "color": "ink"}, {"text": p.meaning}] for p in cu.parts]
    d.table(s, LEFT, y, [250, 140, left_w - 390], body, row_h=52, name="Culture index parts")
    cy = y + 52 * len(body) + 28
    if cu.cards:
        cw = (left_w - 24) // 2
        ch = min(190, BOTTOM - cy)
        for i, c in enumerate(cu.cards):
            d.card(s, LEFT + i * (cw + 24), cy, cw, ch, c.label, c.value, c.note, slim=True, value_size=44)
    if cu.chart:
        x = LEFT + left_w + 32
        w = RIGHT - x
        d.rect(s, x, y, w, BOTTOM - y, "card", line="line", radius=16, name="Chart panel")
        d.chart(s, x + 16, y + 16, w - 32, BOTTOM - y - 32, cu.chart)
    k.notes(s, ["The index = 30% reach + 30% active givers + 20% spread + 20% consistency (weights to be confirmed "
                "by HR)."])
    d.footer(s, k.foot, k.number())


def watch(k: _Deck):
    dk = k.deck
    s = k.slide()
    y = d.head(s, "Watch-outs and wins", "What needs attention, and what went well")
    w = (WIDTH - 24) // 2

    def list_h(items: list[str]) -> int:
        return sum(int(24 * 1.3 * d.lines_needed(t, 24, w - 134)) + 20 for t in items) if items else 40
    box_h = min(BOTTOM - y, max(360, 92 + max(list_h(dk.attention), list_h(dk.wins)) + 40))
    for i, (title, items, colour) in enumerate((("Needs attention", dk.attention, "warn_bar"),
                                                 ("Went well", dk.wins, "ok"))):
        x = LEFT + i * (w + 24)
        d.rect(s, x, y, w, box_h, "card", line="line", radius=16, name=title)
        d.rect(s, x, y, w, 8, colour, name=f"{title} bar")
        d.text(s, x + 32, y + 32, w - 64, 40, title, size=30, bold=True, font=d.HEAD_FONT, color="ink")
        if items:
            d.numbered(s, x + 32, y + 92, w - 64, items, size=24, gap=16)
        else:
            d.text(s, x + 32, y + 92, w - 64, 40, "Nothing to report this quarter.", size=24, color="muted")
    d.footer(s, k.foot, k.number())


def actions(k: _Deck):
    s = k.slide("navy")
    y = d.head(s, "Recommended actions", "What to do next quarter", dark=True)
    d.numbered(s, LEFT, y + 10, WIDTH, k.deck.actions, size=32, gap=26, num_color="gold", color="on_dark",
               divider="accent_line")
    d.footer(s, k.foot, k.number(), dark=True)


def notes(k: _Deck):
    dk = k.deck
    s = k.slide()
    y = d.head(s, "Definitions and data notes", "How to read these figures")
    if dk.terms:
        body = [[{"text": "Term"}, {"text": "Meaning"}]]
        body += [[{"text": t.term, "bold": True, "color": "ink"}, {"text": t.meaning}] for t in dk.terms]
        row_h = min(52, int((BOTTOM - y - 170) / len(body)))
        d.table(s, LEFT, y, [360, WIDTH - 360], body, row_h=row_h, size=21, name="Definitions")
        y += row_h * len(body) + 28
    note = " ".join(x for x in (dk.data_note, dk.meta.version_note, dk.meta.ai_note) if x)
    d.caveat(s, LEFT, y, WIDTH, f"Data notes. {note}", size=22)
    d.footer(s, k.foot, k.number())


# ---------- deck ----------
def build(deck: PackDeck) -> Presentation:
    k = _Deck(deck)
    cover(k)
    glance(k)
    scorecard(k)
    if deck.momentum:
        chart_slide(k, "Momentum", deck.momentum)
    if deck.domains:
        domains(k)
    if deck.participation:
        chart_slide(k, "Participation", deck.participation)
    if deck.missed:
        missed(k)
    if deck.collaboration:
        chart_slide(k, "Collaboration", deck.collaboration,
                    "This shows how recognition travels across the organisation. Whether more cross-domain "
                    "recognition is better is a business choice, not a score.")
    if deck.values:
        chart_slide(k, "Company values", deck.values)
    if deck.culture:
        culture(k)
    if deck.attention or deck.wins:
        watch(k)
    if deck.actions:
        actions(k)
    notes(k)

    m = deck.meta
    cp = k.prs.core_properties
    cp.title = f"BRAVO Executive Pack — {m.period} — {m.entity}"
    cp.subject = "BRAVO recognition executive pack"
    cp.author = cp.last_modified_by = "BRAVO PPT Engine"
    cp.category = m.confidentiality
    cp.comments = f"Generated by bravo-ppt-engine {__version__} from pack schema {deck.schema_version}."
    return k.prs


def pptx_bytes(deck: PackDeck) -> bytes:
    buf = io.BytesIO()
    build(deck).save(buf)
    return buf.getvalue()


def filename(deck: PackDeck) -> str:
    safe = "".join(ch if ch.isalnum() else "-" for ch in f"{deck.meta.entity}-{deck.meta.period}".lower())
    return f"bravo-executive-pack-{safe.strip('-')}.pptx"

