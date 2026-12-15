#!/usr/bin/env python3
"""Run the decision-first GEO-BD initial diagnostic."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.pipeline import DiagnosticPipeline  # noqa: E402
from engine.public_collector import collect_public_inputs  # noqa: E402
from engine.standard_projection import build_standard_contract, render_initial_report  # noqa: E402
from engine.validation.schema_validator import validate_against_schema_file  # noqa: E402


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--input", type=Path, help="Path to a GEO diagnostic input JSON.")
    source.add_argument("--company", help="Company name; builds a conservative public-signal input.")
    parser.add_argument("--website", default="", help="Optional company website for public-signal collection.")
    parser.add_argument("--source-url", action="append", default=[], help="Optional public source URL; repeatable.")
    parser.add_argument("--output", type=Path, help="Write the one-page initial diagnostic Markdown.")
    parser.add_argument("--json", type=Path, help="Write the Standard Diagnostic Contract JSON.")
    parser.add_argument("--offline", action="store_true", help="Do not run external research.")
    parser.add_argument(
        "--research-mode",
        choices=("manual", "provided", "external", "offline"),
        default="offline",
        help="Research mode; offline keeps missing values unknown.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.input:
        try:
            data: dict[str, Any] = json.loads(args.input.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            print(f"INPUT_ERROR: {exc}", file=sys.stderr)
            return 2
        if not isinstance(data, dict):
            print("INPUT_ERROR: input JSON must be an object", file=sys.stderr)
            return 2
    else:
        try:
            data = collect_public_inputs(
                args.company,
                website=args.website,
                source_urls=args.source_url,
                offline=args.offline or args.research_mode == "offline",
            )
        except ValueError as exc:
            print(f"INPUT_ERROR: {exc}", file=sys.stderr)
            return 2

    diagnostic = DiagnosticPipeline(
        offline=args.offline or args.research_mode == "offline",
        research_mode=args.research_mode,
    ).run(data)
    # Legacy omits the scan log and finding severity. Keep them for the Standard decision.
    if "negative_checks" in data:
        diagnostic["negative_checks"] = data["negative_checks"]
    if isinstance(data.get("evidence"), list):
        originals = {str(item.get("id") or f"E{i:03d}"): item
                     for i, item in enumerate(data["evidence"], 1) if isinstance(item, dict)}
        for item in diagnostic["evidence_graph"]["items"]:
            original = originals.get(item["id"], {})
            for key in ("severity", "platform", "negative_signal", "verified", "result"):
                if key in original:
                    item[key] = original[key]
    contract = build_standard_contract(diagnostic, ai_observations=data.get("ai_observations"))
    errors = validate_against_schema_file(contract, ROOT / "schemas" / "diagnostic.schema.json")
    if errors:
        print("STANDARD_CONTRACT_ERROR", file=sys.stderr)
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    markdown = render_initial_report(contract)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(markdown, encoding="utf-8")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(contract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(markdown, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
