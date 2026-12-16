"""Rendering tests (brief §11 items 10-16) plus structural layout guards."""

from __future__ import annotations

import socket

import pytest
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.presentation import caveats
from app.presentation.generator import generate_pptx_bytes
from app.services.validation import validate_payload
from tests.conftest import deck_from_bytes, slide_texts


def build(payload: dict):
    r = validate_payload(payload)
    assert r.valid, r.errors
    return deck_from_bytes(generate_pptx_bytes(r.payload))


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Generation must never make outbound network calls."""
    def blocked(*_a, **_k):
        raise AssertionError("network access attempted during generation")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


def find_slide(prs, kind_text: str):
    for s in prs.slides:
        if any(kind_text in t for t in slide_texts(s)):
            return s
    raise AssertionError(f"no slide containing {kind_text!r}")


# 13, 14, 15 ------------------------------------------------------------------------
@pytest.mark.parametrize("fixture", ["cxo", "dh"])
def test_deck_reopens_with_nine_slides(request, fixture):
    prs = build(request.getfixturevalue(fixture))
    assert len(prs.slides) == 9
    assert prs.slide_width > prs.slide_height  # 16:9 widescreen
    assert abs(prs.slide_width / prs.slide_height - 16 / 9) < 0.01


@pytest.mark.parametrize("fixture", ["cxo", "dh"])
def test_charts_and_tables_are_native_and_editable(request, fixture):
    prs = build(request.getfixturevalue(fixture))
    charts = tables = pictures = 0
    for s in prs.slides:
        for shp in s.shapes:
            charts += int(getattr(shp, "has_chart", False) and shp.has_chart)
            tables += int(getattr(shp, "has_table", False) and shp.has_table)
            pictures += int(shp.shape_type == MSO_SHAPE_TYPE.PICTURE)
    assert charts >= 5 and tables >= 1
    assert pictures == 0  # no screenshots / flattened images


@pytest.mark.parametrize("fixture", ["cxo", "dh"])
def test_all_shapes_within_slide_bounds(request, fixture):
    prs = build(request.getfixturevalue(fixture))
    W, H = prs.slide_width, prs.slide_height
    for i, s in enumerate(prs.slides, 1):
        for shp in s.shapes:
            assert shp.left >= 0 and shp.top >= 0, (i, shp.name)
            assert shp.left + shp.width <= W + 10 and shp.top + shp.height <= H + 10, (i, shp.name)


@pytest.mark.parametrize("fixture", ["cxo", "dh"])
def test_footer_on_every_content_slide(request, fixture):
    prs = build(request.getfixturevalue(fixture))
    for i, s in enumerate(prs.slides, 1):
        texts = slide_texts(s)
        assert any("Confidential" in t for t in texts), i
        if i > 1:
            assert any("Q2 FY 2026–27" in t and "BRAVO" in t for t in texts), i
            assert str(i) in texts


# 10 ---------------------------------------------------------------------------------
def test_null_kpis_render_as_dash_not_zero(cxo_with_nulls_and_warning):
    prs = build(cxo_with_nulls_and_warning)
    snap = prs.slides[1]
    texts = slide_texts(snap)
    assert "—" in texts                       # total_bravos / yoy / recipients
    assert "0" not in texts and "0.0%" not in texts
    assert any("Two units submitted September data" in t for t in texts)  # explicit warning shown
    score = find_slide(prs, "Domain performance scorecard")
    cells = slide_texts(score)
    assert cells.count("—") >= 2              # bravos_given + participation null in row 0
    health = prs.slides[7]
    assert "—" in slide_texts(health)         # null Gini
    assert any("Not available" in t for t in slide_texts(health))


# 11 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("fixture", ["cxo", "dh"])
def test_values_slide_has_methodology_disclaimer(request, fixture):
    prs = build(request.getfixturevalue(fixture))
    values = prs.slides[6]
    assert any(caveats.VALUES_DISCLAIMER in t for t in slide_texts(values))


# 12 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("fixture", ["cxo", "dh"])
def test_headcount_disclaimer_on_every_slide_showing_participation(request, fixture):
    prs = build(request.getfixturevalue(fixture))
    participation = prs.slides[5]
    assert any(caveats.HEADCOUNT_DISCLAIMER in t for t in slide_texts(participation))
    # Scorecard shows giver participation %, so it must carry the disclaimer too.
    assert any(caveats.HEADCOUNT_DISCLAIMER in t for t in slide_texts(prs.slides[3]))


def test_domain_head_attention_slide_shows_disclaimer_for_low_participation(dh):
    prs = build(dh)
    health = prs.slides[7]
    assert any("Unit A-14" in t for t in slide_texts(health))
    assert any(caveats.HEADCOUNT_DISCLAIMER in t for t in slide_texts(health))


def test_engine_disclaimer_shown_even_if_payload_text_differs(cxo):
    cxo["participation"]["required_disclaimer"] = "Headcount is approximate, see BRAVO documentation for details."
    prs = build(cxo)
    assert any(caveats.HEADCOUNT_DISCLAIMER in t for t in slide_texts(prs.slides[5]))


# narrative / evidence -------------------------------------------------------------------------
def test_actions_reference_evidence(cxo):
    prs = build(cxo)
    texts = slide_texts(prs.slides[8])
    assert sum(t.count("Evidence:") for t in texts) == 9


def test_statement_without_evidence_labelled_requires_validation(cxo):
    cxo["narrative"]["achievements"][0]["evidence_metric_ids"] = []
    prs = build(cxo)
    assert any(caveats.REQUIRES_VALIDATION in t for t in slide_texts(prs.slides[8]))


def test_no_actions_shows_discussion_points(cxo):
    cxo["narrative"]["actions"] = []
    cxo["narrative"]["discussion_points"] = [
        {"text": "Is the cross-domain share consistent with programme intent?", "evidence_metric_ids": ["cross_domain_share"]}]
    prs = build(cxo)
    texts = slide_texts(prs.slides[8])
    assert "Discussion points for leadership" in texts
    assert "Management actions" not in texts


def test_supplied_slide_titles_replace_the_engine_titles(cxo):
    cxo["schema_version"] = "1.1.0"
    cxo["narrative"]["slide_titles"] = {"momentum": "Recognition hit a record high this quarter",
                                        "actions": "Three things leadership should do next"}
    prs = build(cxo)
    assert "Recognition hit a record high this quarter" in slide_texts(prs.slides[2])
    assert "Three things leadership should do next" in slide_texts(prs.slides[8])
    assert "Executive snapshot" not in slide_texts(prs.slides[1])   # titles not supplied keep the engine's own


def test_slide_titles_are_length_checked(cxo):
    cxo["narrative"]["slide_titles"] = {"snapshot": "x" * 91}
    assert not validate_payload(cxo).valid
    cxo["narrative"]["slide_titles"] = {"unknown_slide": "Hello"}
    assert not validate_payload(cxo).valid


def test_titles_do_not_invent_targets_or_causes(cxo):
    prs = build(cxo)
    all_text = " ".join(t for s in prs.slides for t in slide_texts(s)).lower()
    for banned in ("target achieved", "culture is improving", "because", "due to", "benchmark"):
        assert banned not in all_text


# scope / privacy -------------------------------------------------------------------------------
def test_domain_head_deck_does_not_add_other_domain_rows(dh):
    prs = build(dh)
    score_texts = slide_texts(prs.slides[3])
    assert "Business Alpha-1" in score_texts
    assert not any(t.startswith("Domain Beta") for t in score_texts)


def test_speaker_notes_contain_metric_definitions(cxo):
    prs = build(cxo)
    notes = prs.slides[1].notes_slide.notes_text_frame.text
    assert "[total_bravos]" in notes


# profiles -----------------------------------------------------------------------------------------
def test_slide_count_variants(cxo):
    cxo["presentation"]["slide_count"] = 8
    assert len(build(cxo).slides) == 8
    cxo["presentation"]["slide_count"] = 10
    prs = build(cxo)
    assert len(prs.slides) == 10
    assert any("Methodology and data notes" in t for t in slide_texts(prs.slides[9]))


def test_appendix_with_many_rows(cxo):
    base = cxo["organisation_scorecard"]["rows"]
    extra = []
    for i in range(3):
        row = dict(base[i])
        row["id"] = f"dom-x{i}"
        row["label"] = f"Domain Extra-{i}"
        row["display_priority"] = 20 + i
        extra.append(row)
    cxo["organisation_scorecard"]["rows"] = base + extra
    cxo["presentation"]["include_appendix"] = True
    prs = build(cxo)
    assert len(prs.slides) == 11  # 9 + full scorecard + methodology
    assert "Domain Extra-2" in slide_texts(prs.slides[9])
    assert "Domain Extra-2" not in slide_texts(prs.slides[3])
    assert any("see appendix" in t for t in slide_texts(prs.slides[3]))


def test_partial_period_is_labelled(cxo):
    cxo["metadata"]["period"]["is_closed"] = False
    cxo["metadata"]["period"]["data_through"] = "2026-09-15"
    cxo["trend"]["monthly"][-1]["is_complete"] = False
    prs = build(cxo)
    assert any("Partial period" in t for t in slide_texts(prs.slides[2]))
    assert any("Partial period" in t for t in slide_texts(prs.slides[0]))


def test_generation_is_deterministic(cxo):
    r = validate_payload(cxo)
    a = deck_from_bytes(generate_pptx_bytes(r.payload))
    b = deck_from_bytes(generate_pptx_bytes(r.payload))
    assert [slide_texts(s) for s in a.slides] == [slide_texts(s) for s in b.slides]
