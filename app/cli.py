"""Command-line entry point (no server needed).

    python -m app.cli validate examples/cxo_sample.json
    python -m app.cli generate examples/cxo_sample.json -o output/cxo_sample.pptx
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.planning.planner import plan_deck
from app.services.file_output import write_deck
from app.services.validation import validate_payload


def _load(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _report(result) -> None:
    for e in result.errors:
        print(f"  ERROR    {e.path}: {e.message}")
    for w in result.warnings:
        print(f"  WARNING  {w.path}: {w.message}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bravo-ppt", description="BRAVO executive PowerPoint engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="validate a payload JSON file")
    v.add_argument("payload")
    g = sub.add_parser("generate", help="validate and generate a .pptx")
    g.add_argument("payload")
    g.add_argument("-o", "--output", required=True, help="output .pptx path")
    args = ap.parse_args(argv)

    result = validate_payload(_load(args.payload))
    if not result.valid:
        print(f"INVALID: {args.payload}")
        _report(result)
        return 2
    print(f"VALID: {args.payload}")
    _report(result)
    plan = plan_deck(result.payload)
    for i, s in enumerate(plan.slides, 1):
        print(f"  {i:>2}. [{s.kind}] {s.title}")
    if args.cmd == "generate":
        out = write_deck(result.payload, Path(args.output))
        print(f"Generated {len(plan.slides)} slides -> {out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
