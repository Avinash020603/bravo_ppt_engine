"""Contract for the Executive Pack deck (pack schema 1.x).

The BRAVO portal sends display-ready content: every number is already calculated and formatted there, every title and
sentence already written (and checked). The engine only lays it out, in the Executive Pack design. Length limits keep
text inside its box; a missing section leaves its slide out. No names of people are ever part of this contract.
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PACK_SCHEMA_MAJOR = 1
PACK_SCHEMA_VERSION = "1.0.0"

Status = Literal["ok", "close", "off", "none"]


def _t(n: int, min_length: int = 1):
    return Annotated[str, Field(min_length=min_length, max_length=n)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Card(Strict):
    label: _t(40)
    value: _t(24)
    note: _t(110, 0) = ""


class StatusCounts(Strict):
    ok: int = Field(0, ge=0)
    close: int = Field(0, ge=0)
    off: int = Field(0, ge=0)
    none: int = Field(0, ge=0)


class Series(Strict):
    name: _t(40)
    values: list[float | None] = Field(max_length=24)


class Chart(Strict):
    kind: Literal["column", "bar", "stacked_bar", "line"]
    categories: list[_t(40)] = Field(min_length=1, max_length=24)
    series: list[Series] = Field(min_length=1, max_length=3)
    unit: Literal["count", "pct", "score"] = "count"
    highlight: list[int] = Field(default_factory=list, description="Category indexes drawn in the accent colour")
    note: _t(120, 0) = ""


class Meta(Strict):
    audience: Literal["cxo", "domain_head"]
    period: _t(24)                   # "Q1 FY26-27"
    entity: _t(60)                   # "Whole company" or a domain name
    months: _t(40)                   # "April – June 2026"
    data_until: _t(24)
    generated: _t(24)
    version_note: _t(120)            # "Live figures, not a published version."
    confidentiality: _t(60) = "Confidential · internal use only"
    ai_note: _t(160, 0) = ""


class Glance(Strict):
    headline: _t(200)
    cards: list[Card] = Field(min_length=1, max_length=4)
    counts: StatusCounts


class ScoreRow(Strict):
    measure: _t(40)
    value: _t(16)
    target: _t(16)
    status: Status
    meaning: _t(60)


class ChartSlide(Strict):
    title: _t(110)
    lede: _t(140, 0) = ""
    chart: Chart | None = None
    cards: list[Card] = Field(default_factory=list, max_length=3)
    caveat: _t(200, 0) = ""


class Cell(Strict):
    value: _t(12)
    status: Status


class OrgRow(Strict):
    label: _t(40)
    cells: list[Cell] = Field(max_length=10)
    counts: StatusCounts


class Domains(Strict):
    title: _t(110)
    columns: list[_t(14)] = Field(min_length=1, max_length=10)
    rows: list[OrgRow] = Field(min_length=1, max_length=14)
    note: _t(160, 0) = ""


class Missed(Strict):
    cards: list[Card] = Field(min_length=1, max_length=3)
    top: list[_t(120)] = Field(default_factory=list, max_length=3)


class Part(Strict):
    name: _t(24)
    score: _t(10)
    meaning: _t(50)


class Culture(Strict):
    index: _t(10)
    parts: list[Part] = Field(min_length=1, max_length=4)
    cards: list[Card] = Field(default_factory=list, max_length=2)
    chart: Chart | None = None


class Term(Strict):
    term: _t(30)
    meaning: _t(120)


class PackDeck(Strict):
    schema_version: Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$")]
    meta: Meta
    glance: Glance
    scorecard: list[ScoreRow] = Field(min_length=1, max_length=10)
    momentum: ChartSlide | None = None
    domains: Domains | None = None
    participation: ChartSlide | None = None
    missed: Missed | None = None
    collaboration: ChartSlide | None = None
    values: ChartSlide | None = None
    culture: Culture | None = None
    attention: list[_t(170)] = Field(default_factory=list, max_length=4)
    wins: list[_t(170)] = Field(default_factory=list, max_length=4)
    actions: list[_t(170)] = Field(default_factory=list, max_length=3)
    terms: list[Term] = Field(default_factory=list, max_length=9)
    data_note: _t(300, 0) = ""

    @field_validator("schema_version")
    @classmethod
    def _major(cls, v: str) -> str:
        if int(v.split(".")[0]) != PACK_SCHEMA_MAJOR:
            raise ValueError(f"unsupported pack schema_version '{v}': this engine supports {PACK_SCHEMA_MAJOR}.x.x")
        return v
