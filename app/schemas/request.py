"""Pydantic v2 models for the BRAVO presentation contract (schema_version 1.x).

These models are the executable form of ``schemas/bravo_presentation.schema.json``
(that file is generated from them by ``tools/export_schema.py`` and checked by a test).

Design rules carried by the contract:
* Every KPI value is supplied by the BRAVO backend. The engine never derives one.
* ``null`` means "unavailable / not applicable". It is never treated as zero.
* Percentages are 0-100, Gini is 0-1, NaN/Infinity are rejected.
* Cross-field business rules (audience vs scope, evidence references, ...) live in
  ``app.services.validation`` so they can report precise JSON paths.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app import SUPPORTED_SCHEMA_MAJOR

# --------------------------------------------------------------------------- primitives

NonNegInt = Annotated[int, Field(ge=0)]
Pct = Annotated[float, Field(ge=0, le=100, description="Percentage, 0-100")]
ChangePct = Annotated[float, Field(ge=-100, description="Percentage change; -100 or higher")]
Gini = Annotated[float, Field(ge=0, le=1, description="Gini coefficient, 0-1")]
MetricId = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[a-z0-9][a-z0-9_.\-]*$")]
Code = Annotated[str, Field(min_length=2, max_length=60, pattern=r"^[A-Z][A-Z0-9_]*$")]
ShortText = Annotated[str, Field(min_length=1, max_length=120)]
Label = Annotated[str, Field(min_length=1, max_length=80)]
StatementText = Annotated[str, Field(min_length=1, max_length=220)]
FinancialYear = Annotated[str, Field(pattern=r"^\d{4}-\d{2}$", description="e.g. 2026-27")]
Quarter = Literal["Q1", "Q2", "Q3", "Q4"]
UploadStatus = Literal["green", "yellow", "red", "not_expected"]
Section = Literal[
    "snapshot", "momentum", "scorecard", "collaboration", "participation",
    "values", "programme_health", "actions",
]

KNOWN_CAVEAT_CODES = {
    "APPROX_HEADCOUNT": "Headcount is approximate (employee records present in BRAVO data).",
    "VALUE_KEYWORD_MAPPING": "Company values inferred from badge-name keyword mapping; requires HR validation.",
    "CULTURE_INDEX_UNVALIDATED": "Culture-index weights are not validated by HR; indicative only.",
    "PARTIAL_PERIOD": "Period is incomplete.",
    "NULL_DOMAIN_EXCLUDED": "Rows with unknown giver or recipient domain are excluded.",
    "NEW_GIVER_HISTORY": "Data starts April 2025; early 'first-ever' counts can be inflated.",
    "ROLLING_WINDOW": "Measured over a rolling window, not the financial quarter.",
    "ORG_AS_AT_AWARD_DATE": "Organisation recorded as at the award date; headcount uses current unit.",
    "IDENTICAL_ROWS_COUNTED": "Identical historical rows are counted under the configured rule.",
    "UNASSIGNED_DIMENSIONS": "Some rows lack domain/business/unit; breakdowns may not sum to totals.",
    "FORECAST_SEASONAL_NAIVE": "Simple seasonal-naive estimate, not a statistical forecast.",
}

FY_QUARTER_MONTHS: dict[str, tuple[int, int]] = {"Q1": (4, 6), "Q2": (7, 9), "Q3": (10, 12), "Q4": (1, 3)}


def fy_quarter_bounds(financial_year: str, quarter: str) -> tuple[date, date]:
    """Return (start, end) dates of a financial-year quarter. FY 2026-27 runs Apr 2026 - Mar 2027."""
    start_year = int(financial_year[:4])
    first_month, last_month = FY_QUARTER_MONTHS[quarter]
    year = start_year + 1 if quarter == "Q4" else start_year
    start = date(year, first_month, 1)
    next_month_start = date(year + 1, 1, 1) if last_month == 12 else date(year, last_month + 1, 1)
    return start, next_month_start - timedelta(days=1)


def fy_label(financial_year: str) -> str:
    """'2026-27' -> 'FY 2026–27'."""
    return f"FY {financial_year[:4]}–{financial_year[5:]}"


def _check_financial_year(v: str) -> str:
    start, end = int(v[:4]), int(v[5:])
    if (start + 1) % 100 != end:
        raise ValueError(f"financial_year '{v}' must span consecutive years, e.g. '{start}-{(start + 1) % 100:02d}'")
    return v


class StrictModel(BaseModel):
    """Base: unknown fields rejected, NaN/Infinity rejected, strings trimmed."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


# --------------------------------------------------------------------------- metadata

class Period(StrictModel):
    type: Literal["financial_quarter"] = Field(description="Only financial-year quarters (April-March) are supported.")
    financial_year: FinancialYear
    quarter: Quarter
    start_date: date
    end_date: date
    is_closed: bool = Field(description="True when the quarter has ended and all its months are in the data.")
    data_through: date | None = Field(default=None, description="Last date covered by the underlying data.")

    _fy = field_validator("financial_year")(_check_financial_year)

    @model_validator(mode="after")
    def _check_quarter_dates(self) -> "Period":
        exp_start, exp_end = fy_quarter_bounds(self.financial_year, self.quarter)
        if (self.start_date, self.end_date) != (exp_start, exp_end):
            raise ValueError(
                f"{self.quarter} {fy_label(self.financial_year)} must cover {exp_start.isoformat()} to "
                f"{exp_end.isoformat()} (financial-year quarters: Q1 Apr-Jun, Q2 Jul-Sep, Q3 Oct-Dec, Q4 Jan-Mar); "
                f"got {self.start_date.isoformat()} to {self.end_date.isoformat()}"
            )
        if self.data_through is not None:
            if self.data_through < self.start_date:
                raise ValueError("data_through is before the start of the reporting period")
            if self.is_closed and self.data_through < self.end_date:
                raise ValueError("is_closed is true but data_through is before end_date; mark the period as not closed")
        return self

    @property
    def label(self) -> str:
        return f"{self.quarter} {fy_label(self.financial_year)}"


class Metadata(StrictModel):
    report_title: ShortText = "BRAVO Executive Review"
    period: Period
    generated_at: datetime
    confidentiality: ShortText = "Confidential — Internal Use Only"
    data_label: ShortText | None = Field(
        default=None,
        description="Optional banner shown on the cover and footer, e.g. 'SYNTHETIC SAMPLE DATA'.",
    )


class PresentationOptions(StrictModel):
    audience: Literal["cxo", "domain_head"]
    slide_count: int = Field(default=9, ge=8, le=10, description="Main-deck length: 8 (compact), 9 (standard), 10 (with methodology slide).")
    theme: Literal["premium_consulting"] = "premium_consulting"
    include_appendix: bool = Field(default=False, description="Append full scorecard / methodology appendix slides.")


class Scope(StrictModel):
    level: Literal["company", "domain"]
    domain_id: Annotated[str, Field(min_length=1, max_length=64)] | None = None
    domain_name: Label | None = None
    scope_label: Label


# --------------------------------------------------------------------------- KPI sections

class Statement(StrictModel):
    text: StatementText
    evidence_metric_ids: list[MetricId] = Field(default_factory=list)


class Summary(StrictModel):
    total_bravos: NonNegInt | None = None
    qoq_change_pct: ChangePct | None = None
    qoq_is_new: bool = Field(default=False, description="Backend marks growth from a zero base as 'New'.")
    yoy_change_pct: ChangePct | None = None
    yoy_is_new: bool = False
    unique_givers: NonNegInt | None = None
    unique_recipients: NonNegInt | None = None
    bravos_given: NonNegInt | None = Field(default=None, description="Domain Head: Bravos given by people in the domain.")
    bravos_received: NonNegInt | None = Field(default=None, description="Domain Head: Bravos received by people in the domain.")
    previous_period_label: ShortText | None = None
    previous_period_start: date | None = None
    previous_period_end: date | None = None
    previous_period_total: NonNegInt | None = None
    prior_year_period_label: ShortText | None = None
    prior_year_period_start: date | None = None
    prior_year_period_end: date | None = None
    prior_year_period_total: NonNegInt | None = None
    quarter_rank: Annotated[int, Field(ge=1)] | None = None
    quarters_in_history: Annotated[int, Field(ge=1)] | None = None
    rank_scope_label: ShortText | None = Field(default=None, description="e.g. 'of 6 financial quarters on record'")

    @model_validator(mode="after")
    def _rank(self) -> "Summary":
        if self.quarter_rank is not None:
            if self.quarters_in_history is None:
                raise ValueError("quarter_rank requires quarters_in_history")
            if self.quarter_rank > self.quarters_in_history:
                raise ValueError("quarter_rank cannot exceed quarters_in_history")
        return self


class MonthPoint(StrictModel):
    period: Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM")]
    label: Annotated[str, Field(min_length=1, max_length=16)]
    total_bravos: NonNegInt | None
    is_complete: bool


class QuarterPoint(StrictModel):
    financial_year: FinancialYear
    quarter: Quarter
    label: Annotated[str, Field(min_length=1, max_length=24)]
    total_bravos: NonNegInt | None
    is_complete: bool

    _fy = field_validator("financial_year")(_check_financial_year)


class Trend(StrictModel):
    monthly: list[MonthPoint] = Field(default_factory=list, max_length=24)
    quarterly: list[QuarterPoint] = Field(default_factory=list, max_length=12)
    insight: Statement | None = None

    @field_validator("monthly")
    @classmethod
    def _months_ordered(cls, v: list[MonthPoint]) -> list[MonthPoint]:
        periods = [m.period for m in v]
        if periods != sorted(set(periods)):
            raise ValueError("monthly periods must be unique and in ascending order")
        return v


class ScorecardRow(StrictModel):
    id: Annotated[str, Field(min_length=1, max_length=64, description="Stable opaque identifier")]
    label: Label
    bravos_given: NonNegInt | None = None
    bravos_received: NonNegInt | None = None
    unique_givers: NonNegInt | None = None
    unique_recipients: NonNegInt | None = None
    giver_participation_pct: Pct | None = None
    recipient_participation_pct: Pct | None = None
    change_qoq_pct: ChangePct | None = None
    change_yoy_pct: ChangePct | None = None
    data_completeness_pct: Pct | None = None
    upload_status: UploadStatus | None = None
    attention_flags: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default_factory=list, max_length=4)
    display_priority: Annotated[int, Field(ge=1)] | None = Field(default=None, description="Backend ordering; 1 shown first.")


class OrganisationScorecard(StrictModel):
    row_level: Literal["domain", "business", "unit"]
    change_basis: Literal["given", "received", "total"] = Field(description="Which count change_qoq_pct/change_yoy_pct refer to.")
    rows: list[ScorecardRow] = Field(default_factory=list, max_length=60)
    omitted_row_count: NonNegInt = 0
    omission_reason: ShortText | None = None
    unassigned_note: Annotated[str, Field(max_length=200)] | None = None

    @field_validator("rows")
    @classmethod
    def _unique_ids(cls, v: list[ScorecardRow]) -> list[ScorecardRow]:
        ids = [r.id for r in v]
        if len(ids) != len(set(ids)):
            raise ValueError("scorecard row ids must be unique")
        return v


class Flow(StrictModel):
    giver_org: Label
    recipient_org: Label
    count: NonNegInt
    share_pct: Pct | None = None


class Collaboration(StrictModel):
    cross_domain_share_pct: Pct | None = None
    within_domain_share_pct: Pct | None = None
    known_domain_bravos_denominator: NonNegInt | None = None
    denominator_description: Annotated[str, Field(max_length=200)] | None = None
    null_domain_excluded: bool
    flow_share_basis: Annotated[str, Field(max_length=160)] | None = Field(
        default=None, description="What each flow's share_pct is a share of.")
    top_flows: list[Flow] = Field(default_factory=list, max_length=20)


class ParticipationRow(StrictModel):
    id: Annotated[str, Field(min_length=1, max_length=64)]
    label: Label
    population_count_approx: NonNegInt | None = None
    unique_givers: NonNegInt | None = None
    unique_recipients: NonNegInt | None = None
    giver_participation_pct: Pct | None = None
    recipient_participation_pct: Pct | None = None


class SupportingIndicator(StrictModel):
    id: MetricId
    label: Label
    value: float | None
    unit: Literal["count", "pct", "ratio"]
    window_label: ShortText = Field(description="Exact window, e.g. 'Rolling 6 months to 30 Sep 2026'.")
    caveat_codes: list[Code] = Field(default_factory=list)


class Participation(StrictModel):
    period_label: ShortText | None = None
    population_count_approx: NonNegInt | None = None
    population_basis: Literal["employee_records_in_bravo_data"]
    unique_givers: NonNegInt | None = None
    unique_recipients: NonNegInt | None = None
    giver_participation_pct: Pct | None = None
    recipient_participation_pct: Pct | None = None
    headcount_is_approximate: Literal[True] = Field(
        description="Must be true under contract 1.x: the population is derived from BRAVO data, not an HR master.")
    required_disclaimer: Annotated[str, Field(min_length=20, max_length=300)]
    row_level: Literal["domain", "business", "unit"] | None = None
    rows: list[ParticipationRow] = Field(default_factory=list, max_length=60)
    supporting_indicators: list[SupportingIndicator] = Field(default_factory=list, max_length=4)


class ValueItem(StrictModel):
    value_id: Annotated[str, Field(min_length=1, max_length=40)]
    value_label: Label
    count: NonNegInt | None
    share_pct: Pct | None = None


class CompanyValues(StrictModel):
    value_method: Literal["badge_name_keyword_mapping"]
    methodology_validated_by_hr: Literal[False] = Field(
        description="False under contract 1.x; a future contract may change this after HR validation.")
    total_value_bravos: NonNegInt | None = None
    all_bravos_denominator: NonNegInt | None = None
    value_share_pct: Pct | None = None
    share_basis_label: Annotated[str, Field(min_length=1, max_length=160)] = Field(
        description="Exact numerator/denominator label, e.g. 'Value Bravos ÷ all Bravos in scope (quarterly report)'.")
    value_item_share_basis: Annotated[str, Field(max_length=160)] | None = Field(
        default=None, description="What each value's share_pct is a share of.")
    values: list[ValueItem] = Field(default_factory=list, max_length=10)
    required_disclaimer: Annotated[str, Field(min_length=20, max_length=300)]

    @model_validator(mode="after")
    def _numerator_le_denominator(self) -> "CompanyValues":
        if (self.total_value_bravos is not None and self.all_bravos_denominator is not None
                and self.total_value_bravos > self.all_bravos_denominator):
            raise ValueError("total_value_bravos cannot exceed all_bravos_denominator")
        return self


class MeasureContext(StrictModel):
    period_label: ShortText
    population_description: Annotated[str, Field(min_length=1, max_length=160)]


class Concentration(StrictModel):
    top_10_giver_share_pct: Pct | None = None
    top_10_giver_share_context: MeasureContext | None = None
    top_10pct_recipient_share_pct: Pct | None = None
    top_10pct_recipient_share_context: MeasureContext | None = None
    recipient_gini: Gini | None = None
    recipient_gini_context: MeasureContext | None = None

    @model_validator(mode="after")
    def _context_required(self) -> "Concentration":
        pairs = {
            "top_10_giver_share_pct": "top_10_giver_share_context",
            "top_10pct_recipient_share_pct": "top_10pct_recipient_share_context",
            "recipient_gini": "recipient_gini_context",
        }
        for name, ctx_name in pairs.items():
            if getattr(self, name) is not None and getattr(self, ctx_name) is None:
                raise ValueError(f"{ctx_name} (period and population) is required when {name} is supplied")
        return self


class UploadStatusCounts(StrictModel):
    green: NonNegInt | None = None
    yellow: NonNegInt | None = None
    red: NonNegInt | None = None
    not_expected: NonNegInt | None = None


class OrgException(StrictModel):
    label: Label
    level: Literal["domain", "business", "unit"]
    status: UploadStatus | None = None
    note: Annotated[str, Field(max_length=80)] | None = None


class LowParticipationOrg(StrictModel):
    label: Label
    level: Literal["domain", "business", "unit"]
    giver_participation_pct: Pct | None = None


class CultureIndex(StrictModel):
    value: Annotated[float, Field(ge=0, le=100)] | None
    window_label: ShortText
    methodology_validated_by_hr: Literal[False]
    note: Annotated[str, Field(max_length=200)] | None = None


class ProgrammeHealth(StrictModel):
    data_completeness_pct: Pct | None = None
    incomplete_bravos: NonNegInt | None = None
    upload_status_period_label: ShortText | None = None
    upload_status_counts: UploadStatusCounts | None = None
    units_missing_data: NonNegInt | None = None
    missing_data_orgs: list[OrgException] = Field(default_factory=list, max_length=30)
    unassigned_bravos: NonNegInt | None = None
    unassigned_note: Annotated[str, Field(max_length=200)] | None = None
    low_participation_threshold_label: ShortText | None = Field(
        default=None, description="Backend rule, e.g. 'Units under 10% giver participation'.")
    low_participation_orgs: list[LowParticipationOrg] = Field(default_factory=list, max_length=30)
    culture_index: CultureIndex | None = None


class Concern(Statement):
    severity: Literal["informational", "caution", "critical"] = "informational"


class Action(Statement):
    owner_role: Annotated[str, Field(max_length=60)] | None = None
    timeframe: Annotated[str, Field(max_length=40)] | None = None


SlideTitle = Annotated[str, Field(min_length=1, max_length=90)]


class SlideTitles(StrictModel):
    """Optional takeaway titles written upstream (schema 1.1). A missing title keeps the engine's own."""
    snapshot: SlideTitle | None = None
    momentum: SlideTitle | None = None
    scorecard: SlideTitle | None = None
    collaboration: SlideTitle | None = None
    participation: SlideTitle | None = None
    values: SlideTitle | None = None
    programme_health: SlideTitle | None = None
    actions: SlideTitle | None = None


class Narrative(StrictModel):
    slide_titles: SlideTitles | None = None
    executive_summary: Statement | None = None
    achievements: list[Statement] = Field(default_factory=list, max_length=3)
    concerns: list[Concern] = Field(default_factory=list, max_length=3)
    actions: list[Action] = Field(default_factory=list, max_length=3)
    discussion_points: list[Statement] = Field(default_factory=list, max_length=3)


class MetricDefinition(StrictModel):
    id: MetricId
    label: Label
    definition: Annotated[str, Field(min_length=1, max_length=300)]
    unit: Literal["count", "pct", "pct_change", "ratio", "index", "gini"]
    period_label: ShortText
    numerator_description: Annotated[str, Field(max_length=200)] | None = None
    denominator_description: Annotated[str, Field(max_length=200)] | None = None
    source: ShortText
    caveat_codes: list[Code] = Field(default_factory=list)


class DataWarning(StrictModel):
    code: Code
    message: Annotated[str, Field(min_length=1, max_length=240)]
    affected_metric_ids: list[MetricId] = Field(default_factory=list)
    severity: Literal["info", "caution", "critical"] = "info"
    applies_to: list[Section] = Field(default_factory=list, description="Slides on which to surface this warning.")


# --------------------------------------------------------------------------- root

class PresentationRequest(StrictModel):
    schema_version: Annotated[str, Field(pattern=r"^\d+\.\d+\.\d+$")]
    metadata: Metadata
    presentation: PresentationOptions
    scope: Scope
    summary: Summary
    trend: Trend
    organisation_scorecard: OrganisationScorecard
    collaboration: Collaboration
    participation: Participation
    company_values: CompanyValues
    concentration: Concentration
    programme_health: ProgrammeHealth
    narrative: Narrative
    metric_definitions: list[MetricDefinition] = Field(min_length=1, max_length=120)
    data_warnings: list[DataWarning] = Field(default_factory=list, max_length=30)

    @field_validator("schema_version")
    @classmethod
    def _major(cls, v: str) -> str:
        major = int(v.split(".")[0])
        if major != SUPPORTED_SCHEMA_MAJOR:
            raise ValueError(f"unsupported schema_version '{v}': this engine supports {SUPPORTED_SCHEMA_MAJOR}.x.x")
        return v

    def metric_ids(self) -> set[str]:
        return {m.id for m in self.metric_definitions}
