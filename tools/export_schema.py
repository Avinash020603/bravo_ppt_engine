"""Regenerate schemas/bravo_presentation.schema.json from the Pydantic models.

    python tools/export_schema.py          # write
    python tools/export_schema.py --check  # exit 1 if the file is out of date

Cross-field business rules (audience vs scope, evidence references, financial-quarter dates,
duplicate metric ids) are enforced by the engine's validation service in addition to this schema.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import SUPPORTED_SCHEMA_VERSION  # noqa: E402
from app.schemas.request import PresentationRequest  # noqa: E402

SCHEMA_PATH = ROOT / "schemas" / "bravo_presentation.schema.json"


def build_schema() -> dict:
    schema = PresentationRequest.model_json_schema(mode="validation")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://bravo.internal/schemas/bravo_presentation/{SUPPORTED_SCHEMA_VERSION}.json",
        "title": "BRAVO presentation payload",
        "description": (
            f"Contract {SUPPORTED_SCHEMA_VERSION} for the standalone BRAVO PowerPoint engine. All KPI values are "
            "calculated by the BRAVO backend; null means unavailable (never zero). Additional cross-field rules "
            "(financial-quarter dates, audience/scope, evidence ids resolving to metric_definitions) are enforced "
            "by the engine."
        ),
        **{k: v for k, v in schema.items() if k not in ("title", "description")},
    }


def render() -> str:
    return json.dumps(build_schema(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = render()
    if args.check:
        current = SCHEMA_PATH.read_text(encoding="utf-8") if SCHEMA_PATH.exists() else ""
        if current != text:
            print("schema file is out of date; run tools/export_schema.py", file=sys.stderr)
            return 1
        print("schema file is up to date")
        return 0
    SCHEMA_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_PATH.write_text(text, encoding="utf-8")
    print(f"wrote {SCHEMA_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
