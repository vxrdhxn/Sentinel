"""Compare scanner detections with the ground truth and compute detection-quality metrics.

Matching: a detection matches an entry when repository, file and line are equal. The
secret type does not have to agree for a match; type agreement is reported separately.
Several detections of the same line (for example the same secret in several commits)
count once.

Counts, for a set of entries:

- TP: secret entries with at least one detection
- FN: secret entries with none
- FP: decoy entries with a detection, plus detections on lines with no entry
  (every unlabeled line is a non-secret by the labeling rules)
- TN: decoy entries with no detection

False-positive rate is FP(decoys) / decoys: unlabeled lines are not counted as negatives,
since there is no fixed number of them.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from backend.evaluation.dataset import GroundTruthEntry, Label

UNTYPED = "untyped"


@dataclass(frozen=True)
class Detection:
    """One finding as Sentinel reported it. Carries no secret material."""

    repository: str
    file: str
    line: int | None
    secret_type: str
    rule: str
    # Sentinel's confidence that it is a real secret (#133).
    confidence: float = 1.0


# Minimum confidences reported separately, to show what filtering on confidence trades.
CONFIDENCE_THRESHOLDS = (0.3, 0.5, 0.7, 0.9)


def parse_location(location: str) -> tuple[str, int | None]:
    """Split a ``path:line`` location. A location without a line number keeps it as None."""
    path, separator, line = location.rpartition(":")
    if separator and line.isdigit():
        return path.replace("\\", "/"), int(line)
    return location.replace("\\", "/"), None


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _summary(rows: list[dict], unlabeled_fp: int = 0) -> dict:
    secrets = [row for row in rows if row["label"] == Label.SECRET]
    decoys = [row for row in rows if row["label"] == Label.DECOY]
    tp = sum(row["detected"] for row in secrets)
    fn = len(secrets) - tp
    fp_decoy = sum(row["detected"] for row in decoys)
    tn = len(decoys) - fp_decoy
    fp = fp_decoy + unlabeled_fp
    typed = sum(row["detected"] and row["type_match"] for row in secrets)
    return {
        "secrets": len(secrets),
        "decoys": len(decoys),
        "true_positives": tp,
        "false_negatives": fn,
        "false_positives": fp,
        "false_positives_on_decoys": fp_decoy,
        "false_positives_unlabeled": unlabeled_fp,
        "true_negatives": tn,
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        "false_positive_rate": _ratio(fp_decoy, fp_decoy + tn),
        "type_accuracy": _ratio(typed, tp),
    }


def evaluate(entries: Iterable[GroundTruthEntry], detections: Iterable[Detection]) -> dict:
    """Score detections against the ground truth. The result is JSON-serializable."""
    entries = list(entries)
    detections = list(detections)
    report = _evaluate(entries, detections)
    report["by_min_confidence"] = {
        f"{threshold:.1f}": _evaluate(
            entries, [item for item in detections if item.confidence >= threshold]
        )["overall"]
        for threshold in CONFIDENCE_THRESHOLDS
    }
    return report


def _evaluate(entries: list[GroundTruthEntry], detections: list[Detection]) -> dict:
    found: dict[tuple[str, str, int | None], list[Detection]] = defaultdict(list)
    for detection in detections:
        found[(detection.repository, detection.file, detection.line)].append(detection)

    rows = []
    for entry in sorted(entries, key=lambda item: item.id):
        hits = found.get(entry.key, [])
        predicted = sorted({hit.secret_type for hit in hits})
        rows.append(
            {
                "id": entry.id,
                "repository": entry.repository,
                "file": entry.file,
                "line": entry.line,
                "label": entry.label.value,
                "secret_type": entry.secret_type.value if entry.secret_type else None,
                "category": entry.category,
                "detected": bool(hits),
                "predicted_types": predicted,
                "rules": sorted({hit.rule for hit in hits}),
                "type_match": entry.secret_type is not None and entry.secret_type in predicted,
            }
        )

    labeled = {entry.key for entry in entries}
    unlabeled = [
        {
            "repository": repository,
            "file": file,
            "line": line,
            "predicted_types": sorted({hit.secret_type for hit in hits}),
            "rules": sorted({hit.rule for hit in hits}),
        }
        for (repository, file, line), hits in found.items()
        if (repository, file, line) not in labeled
    ]
    unlabeled.sort(key=lambda item: (item["repository"], item["file"], item["line"] or 0))

    by_type: dict[str, list[dict]] = defaultdict(list)
    by_category: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_type[row["secret_type"] or UNTYPED].append(row)
        by_category[row["category"]].append(row)

    return {
        "overall": _summary(rows, unlabeled_fp=len(unlabeled)),
        "by_secret_type": {name: _summary(group) for name, group in sorted(by_type.items())},
        "by_category": {
            name: {
                "label": group[0]["label"],
                "entries": len(group),
                "detected": sum(row["detected"] for row in group),
            }
            for name, group in sorted(by_category.items())
        },
        "entries": rows,
        "unlabeled_detections": unlabeled,
    }
