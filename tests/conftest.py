"""Shared fixtures. All data is synthetic; no database or real employee data is used."""

from __future__ import annotations

import copy
import io
import json
from pathlib import Path

import pytest
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def _load(name: str) -> dict:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


_CXO = _load("cxo_sample.json")
_DH = _load("domain_head_sample.json")


@pytest.fixture
def cxo() -> dict:
    return copy.deepcopy(_CXO)


@pytest.fixture
def dh() -> dict:
    return copy.deepcopy(_DH)


@pytest.fixture
def cxo_with_nulls_and_warning(cxo) -> dict:
    """Variant exercising null KPIs and an explicit data warning."""
    cxo["summary"]["total_bravos"] = None
    cxo["summary"]["yoy_change_pct"] = None
    cxo["summary"]["unique_recipients"] = None
    cxo["organisation_scorecard"]["rows"][0]["bravos_given"] = None
    cxo["organisation_scorecard"]["rows"][0]["giver_participation_pct"] = None
    cxo["concentration"]["recipient_gini"] = None
    cxo["concentration"]["recipient_gini_context"] = None
    cxo["data_warnings"].append({
        "code": "LATE_DATA", "message": "Two units submitted September data after the reporting cut-off.",
        "affected_metric_ids": ["total_bravos"], "severity": "caution", "applies_to": ["snapshot"],
    })
    return cxo


def slide_texts(slide) -> list[str]:
    """All visible text on a slide: text boxes, shapes and table cells."""
    out: list[str] = []
    for shp in slide.shapes:
        if shp.has_text_frame and shp.text_frame.text.strip():
            out.append(shp.text_frame.text.strip())
        if getattr(shp, "has_table", False) and shp.has_table:
            for row in shp.table.rows:
                for cell in row.cells:
                    if cell.text_frame.text.strip():
                        out.append(cell.text_frame.text.strip())
    return out


def deck_from_bytes(data: bytes):
    return Presentation(io.BytesIO(data))
