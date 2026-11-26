"""Payload validation: structural (Pydantic) checks followed by BRAVO business/caveat rules.

Returns blocking ``errors`` and non-blocking ``warnings``, each with a JSON path.
Nothing here recalculates a KPI; checks only test consistency of what was supplied.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from app import SUPPORTED_SCHEMA_MAJOR
from app.core.errors import Issue, issues_from_pydantic
from app.schemas.request import KNOWN_CAVEAT_CODES, PresentationRequest

# Visible scorecard rows on the main slide; the rest go to the appendix.
MAX_SCORECARD_ROWS = 8


@dataclass
class ValidationResult:
    payload: PresentationRequest | None
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return self.payload is not None and not self.errors


def _precheck_version(raw: dict[str, Any]) -> Issue | None:
    version = raw.get("schema_version")
    if version is None:
        return Issue("schema_version", "schema_version is required", "missing")
    if not isinstance(version, str) or version.count(".") != 2 or not version.split(".")[0].isdigit():
        return Issue("schema_version", f"schema_version must be a semantic version string such as '1.0.0'", "invalid")
    if int(version.split(".")[0]) != SUPPORTED_SCHEMA_MAJOR:
        return Issue(
            "schema_version",
            f"unsupported schema_version '{version}': this engine supports {SUPPORTED_SCHEMA_MAJOR}.x.x",
            "unsupported_version",
        )
    return None


def _business_rules(p: PresentationRequest) -> tuple[list[Issue], list[Issue]]:
    errors: list[Issue] = []
    warnings: list[Issue] = []
    audience = p.presentation.audience

    # --- audience vs scope ---------------------------------------------------------------
    if audience == "cxo":
        if p.scope.level != "company":
            errors.append(Issue("scope.level", "audience 'cxo' requires scope.level 'company'", "scope_mismatch"))
        if p.scope.domain_id or p.scope.domain_name:
            errors.append(Issue("scope.domain_id", "audience 'cxo' must not carry a domain_id/domain_name", "scope_mismatch"))
        if p.organisation_scorecard.row_level != "domain":
            errors.append(Issue("organisation_scorecard.row_level",
                                "CXO scorecard rows must represent domains (row_level 'domain')", "scope_mismatch"))
    else:  # domain_head
        if p.scope.level != "domain":
            errors.append(Issue("scope.level", "audience 'domain_head' requires scope.level 'domain'", "scope_mismatch"))
        if not p.scope.domain_id:
            errors.append(Issue("scope.domain_id", "audience 'domain_head' requires scope.domain_id", "missing"))
        if not p.scope.domain_name:
            errors.append(Issue("scope.domain_name", "audience 'domain_head' requires scope.domain_name", "missing"))
        if p.organisation_scorecard.row_level not in ("business", "unit"):
            errors.append(Issue("organisation_scorecard.row_level",
                                "Domain Head scorecard rows must be 'business' or 'unit' within the domain", "scope_mismatch"))

    # --- metric definitions --------------------------------------------------------------
    seen: dict[str, int] = {}
    for i, m in enumerate(p.metric_definitions):
        if m.id in seen:
            errors.append(Issue(f"metric_definitions[{i}].id",
                                f"duplicate metric id '{m.id}' (first defined at metric_definitions[{seen[m.id]}])",
                                "duplicate_id"))
        else:
            seen[m.id] = i
        for j, code in enumerate(m.caveat_codes):
            if code not in KNOWN_CAVEAT_CODES:
                warnings.append(Issue(f"metric_definitions[{i}].caveat_codes[{j}]",
                                      f"unrecognised caveat code '{code}' will be displayed as supplied", "unknown_caveat"))
    known = set(seen)

    # --- evidence references ---------------------------------------------------------------
    statements: list[tuple[str, Any]] = []
    n = p.narrative
    if n.executive_summary:
        statements.append(("narrative.executive_summary", n.executive_summary))
    if p.trend.insight:
        statements.append(("trend.insight", p.trend.insight))
    for group in ("achievements", "concerns", "actions", "discussion_points"):
        for i, s in enumerate(getattr(n, group)):
            statements.append((f"narrative.{group}[{i}]", s))

    for path, s in statements:
        if not s.evidence_metric_ids:
            if not path.startswith("narrative.discussion_points"):
                warnings.append(Issue(path, "statement has no evidence_metric_ids; it will be labelled 'Requires validation'",
                                      "no_evidence"))
        for j, mid in enumerate(s.evidence_metric_ids):
            if mid not in known:
                errors.append(Issue(f"{path}.evidence_metric_ids[{j}]",
                                    f"evidence id '{mid}' does not match any metric_definitions id", "unknown_evidence"))

    for i, w in enumerate(p.data_warnings):
        for j, mid in enumerate(w.affected_metric_ids):
            if mid not in known:
                errors.append(Issue(f"data_warnings[{i}].affected_metric_ids[{j}]",
                                    f"metric id '{mid}' does not match any metric_definitions id", "unknown_metric"))

    # --- interpretation notices (non-blocking) -------------------------------------------------
    period = p.metadata.period
    if not period.is_closed:
        warnings.append(Issue("metadata.period.is_closed",
                              "reporting quarter is not closed; slides will carry a partial-period label "
                              "(closed quarters are preferred for executive packs)", "partial_period"))
    if p.trend.monthly and len(p.trend.monthly) < 12:
        warnings.append(Issue("trend.monthly", f"only {len(p.trend.monthly)} months supplied; 12-13 are recommended",
                              "short_trend"))
    rows = len(p.organisation_scorecard.rows)
    if rows > MAX_SCORECARD_ROWS:
        where = "the appendix" if p.presentation.include_appendix else "nowhere (set include_appendix to show them)"
        warnings.append(Issue("organisation_scorecard.rows",
                              f"{rows} rows supplied; the main slide shows {MAX_SCORECARD_ROWS} by display_priority, "
                              f"the remainder appear in {where}", "rows_truncated"))
    c = p.collaboration
    if c.cross_domain_share_pct is not None and c.within_domain_share_pct is not None:
        if abs(c.cross_domain_share_pct + c.within_domain_share_pct - 100) > 1.0:
            warnings.append(Issue("collaboration", "cross- and within-domain shares do not sum to ~100%; "
                                  "values are rendered as supplied", "share_mismatch"))
    if not n.actions:
        warnings.append(Issue("narrative.actions", "no actions supplied; the final slide will show "
                              "'Discussion points for leadership' instead of recommendations", "no_actions"))
    if p.programme_health.culture_index is not None:
        warnings.append(Issue("programme_health.culture_index",
                              "culture index will be shown as an indicative measure with an HR-validation caveat",
                              "culture_index_indicative"))
    return errors, warnings


def validate_payload(raw: Any) -> ValidationResult:
    if not isinstance(raw, dict):
        return ValidationResult(None, [Issue("$", "request body must be a JSON object", "invalid_type")])
    version_issue = _precheck_version(raw)
    if version_issue:
        return ValidationResult(None, [version_issue])
    try:
        payload = PresentationRequest.model_validate(raw)
    except ValidationError as exc:
        return ValidationResult(None, issues_from_pydantic(exc))
    errors, warnings = _business_rules(payload)
    return ValidationResult(None if errors else payload, errors, warnings)
