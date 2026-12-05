"""Measure Sentinel's detection quality against the labeled evaluation set.

    uv run python -m backend.scripts.evaluate_detection
    uv run python -m backend.scripts.evaluate_detection --format json --output report.json

Materializes the synthetic repositories in evaluation/ into a temporary directory, scans
them through Sentinel's scanner pipeline with Gitleaks, and prints precision, recall,
F1-score and false-positive rate, overall and per secret type. Same inputs, same report.
See docs/evaluation.md.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from backend.evaluation.dataset import DEFAULT_DATASET_DIR, DatasetError
from backend.evaluation.report import to_json, to_markdown
from backend.evaluation.runner import EvaluationError, run_evaluation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="evaluate_detection",
        description="Score Sentinel's detections against the labeled evaluation set.",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="evaluation set directory (default: evaluation/)",
    )
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--output", type=Path, help="write the report here instead of stdout")
    parser.add_argument(
        "--scan-history",
        action="store_true",
        help="scan all refs, as the scan_history scan option does",
    )
    parser.add_argument("--gitleaks", help="path to the gitleaks executable (default: on PATH)")
    parser.add_argument("--timeout", type=float, default=300.0, help="per-repository timeout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run_evaluation(
            args.dataset,
            gitleaks_path=args.gitleaks,
            scan_history=args.scan_history,
            timeout_seconds=args.timeout,
        )
    except (DatasetError, EvaluationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    text = to_json(report) if args.format == "json" else to_markdown(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8", newline="\n")
        print(f"report written to {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
