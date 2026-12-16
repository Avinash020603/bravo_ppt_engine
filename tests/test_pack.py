"""Executive Pack deck (pack schema 1.x): synthetic sample only, no network."""
from __future__ import annotations

import copy
import io
import json
import socket

import pytest
from pptx import Presentation
from pptx.util import Emu

from app.pack.render import pptx_bytes
from app.pack.schema import PackDeck
from tests.conftest import EXAMPLES, slide_texts
from tests.test_api import dev_client  # noqa: F401  (fixture)

SAMPLE = json.loads((EXAMPLES / "pack_sample.json").read_text(encoding="utf-8"))


@pytest.fixture
def pack() -> dict:
    return copy.deepcopy(SAMPLE)


@pytest.fixture(autouse=True)
def no_network(request, monkeypatch):
    if "dev_client" in request.fixturenames:       # the HTTP test client needs a local socket
        return

    def blocked(*_a, **_k):
        raise AssertionError("network access attempted during generation")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


def build(p: dict):
    return Presentation(io.BytesIO(pptx_bytes(PackDeck.model_validate(p))))


def all_text(prs) -> str:
    return " ".join(t for s in prs.slides for t in slide_texts(s))


def test_full_deck_has_the_design_slides_in_order(pack):
    prs = build(pack)
    assert len(prs.slides) == 13
    eyebrows = [next((t for t in slide_texts(s) if t.isupper()), "") for s in prs.slides]
    assert eyebrows[1:] == ["AT A GLANCE", "SCORECARD", "MOMENTUM", "DOMAINS COMPARED", "PARTICIPATION",
                            "WHO IS BEING MISSED", "COLLABORATION", "COMPANY VALUES", "CULTURE AND FAIRNESS",
                            "WATCH-OUTS AND WINS", "RECOMMENDED ACTIONS", "DEFINITIONS AND DATA NOTES"]


def test_status_is_always_a_word(pack):
    text = all_text(build(pack))
    for word in ("On target", "Close", "Off target", "No target"):
        assert word in text


def test_charts_and_tables_are_native(pack):
    prs = build(pack)
    charts = sum(1 for s in prs.slides for sh in s.shapes if sh.has_chart)
    tables = sum(1 for s in prs.slides for sh in s.shapes if sh.has_table)
    assert charts == 5 and tables == 4
    assert not any(sh.shape_type == 13 for s in prs.slides for sh in s.shapes)    # no pictures


def test_everything_inside_the_slide(pack):
    prs = build(pack)
    for i, s in enumerate(prs.slides, 1):
        for sh in s.shapes:
            assert sh.left >= 0 and sh.top >= 0, (i, sh.name)
            assert sh.left + sh.width <= prs.slide_width + Emu(10), (i, sh.name)
            assert sh.top + sh.height <= prs.slide_height + Emu(10), (i, sh.name)


def test_missing_sections_leave_their_slides_out(pack):
    for key in ("momentum", "domains", "participation", "missed", "collaboration", "values", "culture"):
        pack[key] = None
    pack["attention"] = pack["wins"] = pack["actions"] = []
    prs = build(pack)
    assert len(prs.slides) == 4          # cover, at a glance, scorecard, definitions


def test_text_limits_and_unknown_fields_are_rejected(pack):
    bad = copy.deepcopy(pack)
    bad["glance"]["headline"] = "x" * 201
    with pytest.raises(ValueError):
        PackDeck.model_validate(bad)
    bad = copy.deepcopy(pack)
    bad["scorecard"][0]["status"] = "green"
    with pytest.raises(ValueError):
        PackDeck.model_validate(bad)
    bad = copy.deepcopy(pack)
    bad["people"] = ["anyone"]
    with pytest.raises(ValueError):
        PackDeck.model_validate(bad)
    bad = copy.deepcopy(pack)
    bad["schema_version"] = "2.0.0"
    with pytest.raises(ValueError):
        PackDeck.model_validate(bad)


def test_api_returns_the_deck(dev_client, pack):
    r = dev_client.post("/api/v1/decks/executive-pack", json=pack)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert "bravo-executive-pack-whole-company-q2-fy26-27.pptx" in r.headers["content-disposition"]
    pack["glance"]["cards"] = []
    r = dev_client.post("/api/v1/decks/executive-pack", json=pack)
    assert r.status_code == 422 and r.json()["errors"][0]["path"] == "glance.cards"
