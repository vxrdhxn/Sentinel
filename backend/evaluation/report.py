"""Render an evaluation report as JSON or Markdown. Reports never contain secret values."""

from __future__ import annotations

import json


def to_json(report: dict) -> str:
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def _number(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def _table(headers: list[str], rows: list[list[object]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return lines


def _metric_row(name: str, summary: dict) -> list[object]:
    return [
        name,
        summary["secrets"],
        summary["decoys"],
        summary["true_positives"],
        summary["false_positives"],
        summary["false_negatives"],
        summary["true_negatives"],
        _number(summary["precision"]),
        _number(summary["recall"]),
        _number(summary["f1"]),
        _number(summary["false_positive_rate"]),
        _number(summary["type_accuracy"]),
    ]


METRIC_HEADERS = [
    "Scope",
    "Secrets",
    "Decoys",
    "TP",
    "FP",
    "FN",
    "TN",
    "Precision",
    "Recall",
    "F1",
    "FPR",
    "Type accuracy",
]


def _where(row: dict) -> str:
    return f"`{row['repository']}/{row['file']}:{row['line']}`"


def to_markdown(report: dict) -> str:
    configuration = report["configuration"]
    dataset = report["dataset"]
    lines = ["# Sentinel detection evaluation", "", "## Configuration", ""]
    lines += _table(["Setting", "Value"], [[k, f"`{v}`"] for k, v in configuration.items()])
    lines += ["", "## Dataset", ""]
    lines += _table(["Property", "Value"], [[k, f"`{v}`"] for k, v in dataset.items()])

    lines += ["", "## Metrics", ""]
    rows = [_metric_row("**overall**", report["overall"])]
    rows += [_metric_row(name, summary) for name, summary in report["by_secret_type"].items()]
    lines += _table(METRIC_HEADERS, rows)
    lines += [
        "",
        "FP in the overall row includes detections on unlabeled lines; per-type rows count "
        "labeled entries only. FPR = FP on decoys / decoys.",
    ]

    if report.get("by_min_confidence"):
        lines += ["", "## Metrics by minimum confidence", ""]
        lines += _table(
            METRIC_HEADERS,
            [
                _metric_row(f"confidence >= {threshold}", summary)
                for threshold, summary in report["by_min_confidence"].items()
            ],
        )
        lines += [
            "",
            "Only detections at or above the confidence count. Raising the threshold should "
            "remove false positives faster than true positives.",
        ]

    lines += ["", "## Detection by category", ""]
    lines += _table(
        ["Category", "Label", "Entries", "Detected"],
        [
            [name, item["label"], item["entries"], item["detected"]]
            for name, item in report["by_category"].items()
        ],
    )

    entries = report["entries"]
    missed = [row for row in entries if row["label"] == "secret" and not row["detected"]]
    flagged = [row for row in entries if row["label"] == "decoy" and row["detected"]]
    mistyped = [
        row
        for row in entries
        if row["label"] == "secret" and row["detected"] and not row["type_match"]
    ]

    lines += ["", "## Missed secrets (false negatives)", ""]
    lines += (
        _table(
            ["Entry", "Location", "Type", "Category"],
            [[r["id"], _where(r), r["secret_type"], r["category"]] for r in missed],
        )
        if missed
        else ["None."]
    )

    lines += ["", "## Flagged decoys (false positives)", ""]
    lines += (
        _table(
            ["Entry", "Location", "Category", "Rules"],
            [[r["id"], _where(r), r["category"], ", ".join(r["rules"])] for r in flagged],
        )
        if flagged
        else ["None."]
    )

    lines += ["", "## Detected with a different type", ""]
    lines += (
        _table(
            ["Entry", "Expected", "Reported", "Rules"],
            [
                [r["id"], r["secret_type"], ", ".join(r["predicted_types"]), ", ".join(r["rules"])]
                for r in mistyped
            ],
        )
        if mistyped
        else ["None."]
    )

    unlabeled = report["unlabeled_detections"]
    lines += ["", "## Detections on unlabeled lines", ""]
    lines += (
        _table(
            ["Location", "Reported", "Rules"],
            [
                [_where(r), ", ".join(r["predicted_types"]), ", ".join(r["rules"])]
                for r in unlabeled
            ],
        )
        if unlabeled
        else ["None."]
    )
    return "\n".join(lines) + "\n"
