"""The published JSON Schema must match the Pydantic models and accept both samples."""

from __future__ import annotations

import json

import jsonschema

from tests.conftest import EXAMPLES, ROOT
from tools.export_schema import SCHEMA_PATH, render


def test_schema_file_in_sync_with_models():
    assert SCHEMA_PATH.read_text(encoding="utf-8") == render(), "run: python tools/export_schema.py"


def test_samples_valid_against_json_schema():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)
    for name in ("cxo_sample.json", "domain_head_sample.json"):
        validator.validate(json.loads((EXAMPLES / name).read_text(encoding="utf-8")))


def test_samples_are_marked_synthetic():
    for name in ("cxo_sample.json", "domain_head_sample.json"):
        data = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
        assert "synthetic" in data["metadata"]["data_label"].lower()
    assert (ROOT / "schemas").is_dir()
