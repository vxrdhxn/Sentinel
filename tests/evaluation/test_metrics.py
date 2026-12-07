from __future__ import annotations

import pytest

from backend.evaluation.dataset import GroundTruthEntry
from backend.evaluation.metrics import UNTYPED, Detection, evaluate, parse_location


def entry(id: str, line: int, label: str, secret_type: str | None, category: str):
    return GroundTruthEntry(
        id=id,
        repository="repo",
        file="app.py",
        line=line,
        label=label,
        secret_type=secret_type,
        category=category,
    )


def hit(line: int | None, secret_type: str = "access_token", rule: str = "github-pat"):
    return Detection(
        repository="repo", file="app.py", line=line, secret_type=secret_type, rule=rule
    )


ENTRIES = [
    entry("s1", 1, "secret", "access_token", "hardcoded"),
    entry("s2", 2, "secret", "access_token", "hardcoded"),
    entry("s3", 3, "secret", "generic_credential", "hardcoded"),
    entry("d1", 4, "decoy", "access_token", "placeholder"),
    entry("d2", 5, "decoy", None, "high_entropy_non_secret"),
    entry("d3", 6, "decoy", None, "high_entropy_non_secret"),
]


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("src/app.py:12", ("src/app.py", 12)),
        ("src\\app.py:3", ("src/app.py", 3)),
        ("C:\\repo\\app.py:7", ("C:/repo/app.py", 7)),
        ("app.py", ("app.py", None)),
        ("app.py:abc", ("app.py:abc", None)),
    ],
)
def test_parse_location(location: str, expected: tuple[str, int | None]) -> None:
    assert parse_location(location) == expected


def test_counts_and_ratios() -> None:
    detections = [
        hit(1),
        hit(1, rule="generic-api-key"),  # same line twice counts once
        hit(3, secret_type="unknown", rule="generic-api-key"),
        hit(5, secret_type="unknown", rule="generic-api-key"),
        hit(99, secret_type="unknown", rule="generic-api-key"),  # unlabeled line
    ]

    result = evaluate(ENTRIES, detections)
    overall = result["overall"]

    assert (overall["true_positives"], overall["false_negatives"]) == (2, 1)
    assert overall["false_positives_on_decoys"] == 1
    assert overall["false_positives_unlabeled"] == 1
    assert (overall["false_positives"], overall["true_negatives"]) == (2, 2)
    assert overall["precision"] == 0.5  # 2 / (2 + 2)
    assert overall["recall"] == 0.6667  # 2 / 3
    assert overall["f1"] == 0.5714  # 4 / (4 + 2 + 1)
    assert overall["false_positive_rate"] == 0.3333  # 1 / 3 decoys
    assert overall["type_accuracy"] == 0.5  # s1 typed right, s3 reported as unknown


def test_per_type_and_category_breakdown() -> None:
    result = evaluate(ENTRIES, [hit(1), hit(3, secret_type="unknown"), hit(5, "unknown")])

    tokens = result["by_secret_type"]["access_token"]
    assert (tokens["secrets"], tokens["decoys"]) == (2, 1)
    assert tokens["recall"] == 0.5 and tokens["precision"] == 1.0

    untyped = result["by_secret_type"][UNTYPED]
    assert untyped["recall"] is None
    assert untyped["false_positive_rate"] == 0.5

    assert result["by_category"]["high_entropy_non_secret"] == {
        "label": "decoy",
        "entries": 2,
        "detected": 1,
    }


def test_entry_rows_record_rules_and_types() -> None:
    result = evaluate(ENTRIES, [hit(1), hit(1, rule="generic-api-key")])
    row = next(item for item in result["entries"] if item["id"] == "s1")
    assert row["detected"] and row["type_match"]
    assert row["rules"] == ["generic-api-key", "github-pat"]
    assert row["predicted_types"] == ["access_token"]


def test_no_detections_gives_undefined_precision() -> None:
    overall = evaluate(ENTRIES, [])["overall"]
    assert overall["precision"] is None
    assert overall["recall"] == 0.0
    assert overall["false_positive_rate"] == 0.0
    assert overall["type_accuracy"] is None


def test_detection_without_line_is_unlabeled() -> None:
    result = evaluate(ENTRIES, [hit(None)])
    assert result["overall"]["false_positives_unlabeled"] == 1
    assert result["unlabeled_detections"][0]["line"] is None


def test_metrics_by_minimum_confidence() -> None:
    detections = [
        Detection("repo", "app.py", 1, "access_token", "github-pat", confidence=0.95),
        Detection("repo", "app.py", 3, "unknown", "generic-api-key", confidence=0.6),
        Detection("repo", "app.py", 5, "unknown", "generic-api-key", confidence=0.13),
    ]

    by_confidence = evaluate(ENTRIES, detections)["by_min_confidence"]

    assert list(by_confidence) == ["0.3", "0.5", "0.7", "0.9"]
    # The low-confidence decoy hit drops out first...
    assert by_confidence["0.3"]["false_positives"] == 0
    assert by_confidence["0.3"]["true_positives"] == 2
    # ...then the generic true positive.
    assert by_confidence["0.7"]["true_positives"] == 1
    assert by_confidence["0.9"]["precision"] == 1.0


def test_detections_default_to_full_confidence() -> None:
    by_confidence = evaluate(ENTRIES, [hit(1)])["by_min_confidence"]

    assert by_confidence["0.9"]["true_positives"] == 1
