"""Contract and business-rule validation tests (brief §11 items 1-9 and §8.3)."""

from __future__ import annotations

import pytest

from app.schemas.request import fy_quarter_bounds
from app.services.validation import validate_payload


def errors_at(result, prefix: str) -> list[str]:
    return [f"{e.path}: {e.message}" for e in result.errors if e.path.startswith(prefix)]


# 1 -----------------------------------------------------------------------------------
def test_both_samples_validate(cxo, dh):
    for payload in (cxo, dh):
        r = validate_payload(payload)
        assert r.valid, r.errors
        assert r.payload is not None


def test_null_and_warning_variant_validates(cxo_with_nulls_and_warning):
    r = validate_payload(cxo_with_nulls_and_warning)
    assert r.valid, r.errors
    assert r.payload.summary.total_bravos is None  # null kept as null, not 0


# 2 -----------------------------------------------------------------------------------
@pytest.mark.parametrize("version", ["2.0.0", "0.9.0"])
def test_unsupported_schema_version_rejected(cxo, version):
    cxo["schema_version"] = version
    r = validate_payload(cxo)
    assert not r.valid
    assert r.errors[0].path == "schema_version"
    assert "unsupported" in r.errors[0].message


def test_minor_version_accepted(cxo):
    cxo["schema_version"] = "1.3.0"
    assert validate_payload(cxo).valid


def test_unknown_audience_rejected(cxo):
    cxo["presentation"]["audience"] = "board"
    r = validate_payload(cxo)
    assert errors_at(r, "presentation.audience")


# 3 -----------------------------------------------------------------------------------
def test_invalid_financial_quarter_dates_rejected(cxo):
    # Calendar-quarter logic (Q2 = Apr-Jun) must be rejected for financial Q2.
    cxo["metadata"]["period"]["start_date"] = "2026-04-01"
    cxo["metadata"]["period"]["end_date"] = "2026-06-30"
    r = validate_payload(cxo)
    msgs = errors_at(r, "metadata.period")
    assert msgs and "2026-07-01" in msgs[0]


def test_financial_year_must_be_consecutive(cxo):
    cxo["metadata"]["period"]["financial_year"] = "2026-28"
    assert errors_at(validate_payload(cxo), "metadata.period")


@pytest.mark.parametrize("fy,q,start,end", [
    ("2026-27", "Q1", "2026-04-01", "2026-06-30"),
    ("2026-27", "Q2", "2026-07-01", "2026-09-30"),
    ("2026-27", "Q3", "2026-10-01", "2026-12-31"),
    ("2026-27", "Q4", "2027-01-01", "2027-03-31"),
])
def test_financial_quarter_mapping(fy, q, start, end):
    s, e = fy_quarter_bounds(fy, q)
    assert (s.isoformat(), e.isoformat()) == (start, end)


def test_closed_period_cannot_end_before_data_through(cxo):
    cxo["metadata"]["period"]["data_through"] = "2026-09-15"
    assert errors_at(validate_payload(cxo), "metadata.period")


# 4 -----------------------------------------------------------------------------------
def test_cxo_with_domain_scope_rejected(cxo):
    cxo["scope"].update(level="domain", domain_id="dom-a", domain_name="Domain Alpha")
    r = validate_payload(cxo)
    assert errors_at(r, "scope.level")


def test_cxo_scorecard_must_be_domains(cxo):
    cxo["organisation_scorecard"]["row_level"] = "unit"
    assert errors_at(validate_payload(cxo), "organisation_scorecard.row_level")


# 5 -----------------------------------------------------------------------------------
@pytest.mark.parametrize("field", ["domain_id", "domain_name"])
def test_domain_head_without_domain_identity_rejected(dh, field):
    dh["scope"][field] = None
    r = validate_payload(dh)
    assert errors_at(r, f"scope.{field}")


def test_domain_head_with_company_scope_rejected(dh):
    dh["scope"]["level"] = "company"
    assert errors_at(validate_payload(dh), "scope.level")


# 6 -----------------------------------------------------------------------------------
@pytest.mark.parametrize("path,value", [
    (("participation", "giver_participation_pct"), 120.0),
    (("collaboration", "cross_domain_share_pct"), -1.0),
    (("company_values", "value_share_pct"), 100.5),
    (("programme_health", "data_completeness_pct"), 101),
])
def test_percentages_out_of_range_rejected(cxo, path, value):
    cxo[path[0]][path[1]] = value
    r = validate_payload(cxo)
    assert errors_at(r, ".".join(path))


def test_scorecard_row_percentage_rejected_with_row_path(cxo):
    cxo["organisation_scorecard"]["rows"][2]["data_completeness_pct"] = 140
    r = validate_payload(cxo)
    assert errors_at(r, "organisation_scorecard.rows[2].data_completeness_pct")


# 7 -----------------------------------------------------------------------------------
@pytest.mark.parametrize("value", [1.2, -0.1])
def test_gini_out_of_range_rejected(cxo, value):
    cxo["concentration"]["recipient_gini"] = value
    assert errors_at(validate_payload(cxo), "concentration.recipient_gini")


def test_nan_and_infinity_rejected(cxo):
    cxo["summary"]["qoq_change_pct"] = float("nan")
    assert errors_at(validate_payload(cxo), "summary.qoq_change_pct")
    cxo["summary"]["qoq_change_pct"] = float("inf")
    assert errors_at(validate_payload(cxo), "summary.qoq_change_pct")


# 8 -----------------------------------------------------------------------------------
def test_missing_headcount_disclaimer_rejected(cxo):
    del cxo["participation"]["required_disclaimer"]
    assert errors_at(validate_payload(cxo), "participation.required_disclaimer")


@pytest.mark.parametrize("value", [False, None])
def test_headcount_not_flagged_approximate_rejected(cxo, value):
    cxo["participation"]["headcount_is_approximate"] = value
    assert errors_at(validate_payload(cxo), "participation.headcount_is_approximate")


def test_value_method_must_be_keyword_mapping_and_unvalidated(cxo):
    cxo["company_values"]["methodology_validated_by_hr"] = True
    assert errors_at(validate_payload(cxo), "company_values.methodology_validated_by_hr")
    cxo["company_values"]["methodology_validated_by_hr"] = False
    del cxo["company_values"]["required_disclaimer"]
    assert errors_at(validate_payload(cxo), "company_values.required_disclaimer")


# 9 -----------------------------------------------------------------------------------
def test_unknown_evidence_id_rejected_with_path(cxo):
    cxo["narrative"]["concerns"][1]["evidence_metric_ids"] = ["does_not_exist"]
    r = validate_payload(cxo)
    msgs = errors_at(r, "narrative.concerns[1].evidence_metric_ids[0]")
    assert msgs and "does_not_exist" in msgs[0]


def test_statement_without_evidence_warns(cxo):
    cxo["narrative"]["achievements"][0]["evidence_metric_ids"] = []
    r = validate_payload(cxo)
    assert r.valid
    assert any(w.code == "no_evidence" for w in r.warnings)


def test_warning_with_unknown_metric_rejected(cxo):
    cxo["data_warnings"][0]["affected_metric_ids"] = ["nope"]
    assert errors_at(validate_payload(cxo), "data_warnings[0].affected_metric_ids[0]")


# other contract rules ---------------------------------------------------------------------
def test_duplicate_metric_ids_rejected(cxo):
    cxo["metric_definitions"].append(dict(cxo["metric_definitions"][0]))
    r = validate_payload(cxo)
    assert any(e.code == "duplicate_id" for e in r.errors)


@pytest.mark.parametrize("count", [7, 11])
def test_slide_count_bounds(cxo, count):
    cxo["presentation"]["slide_count"] = count
    assert errors_at(validate_payload(cxo), "presentation.slide_count")


def test_unknown_fields_rejected(cxo):
    cxo["summary"]["invented_target"] = 5000
    assert errors_at(validate_payload(cxo), "summary.invented_target")


def test_quarter_rank_requires_history(cxo):
    cxo["summary"]["quarters_in_history"] = None
    assert errors_at(validate_payload(cxo), "summary")


def test_concentration_requires_context(cxo):
    cxo["concentration"]["top_10_giver_share_context"] = None
    assert errors_at(validate_payload(cxo), "concentration")


def test_partial_period_produces_warning(cxo):
    cxo["metadata"]["period"]["is_closed"] = False
    cxo["metadata"]["period"]["data_through"] = "2026-09-15"
    r = validate_payload(cxo)
    assert r.valid
    assert any(w.code == "partial_period" for w in r.warnings)


def test_non_object_body_rejected():
    r = validate_payload([1, 2, 3])
    assert not r.valid and r.errors[0].path == "$"
