"""Evaluate answered-ask classifications against independently labeled cases."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scoring import valid_review

LABELS = ("pass", "partial", "fail")
ABSTAIN = "abstain"


def load_rows(path, expected_sha256=None):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256.lower():
        raise ValueError(f"{path}: frozen dataset SHA-256 mismatch")
    records = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(records, list):
        raise ValueError(f"{path}: expected an array of rows")
    rows = {}
    for row in records:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"] or row["id"] in rows:
            raise ValueError(f"{path}: each row requires a unique nonempty string id")
        rows[row["id"]] = row
    return rows, digest


def evaluate_case(case, prediction):
    gold = case["label"]
    if gold not in (*LABELS, "unknown", "not_applicable"):
        raise ValueError(f"{case['id']}: unsupported gold label")
    review = prediction.get("review") if prediction else None
    valid = review is not None and valid_review(review, case, set(case["applicablePolicyIds"]))
    claimed_label = ABSTAIN
    if valid:
        finding = next(item for item in review["findings"] if item["dimension"] == "answered_ask")
        if finding["status"] in LABELS:
            claimed_label = finding["status"]
    return {
        "id": case["id"],
        "language": case["language"],
        "channel": case["channel"],
        "gold": gold,
        "predicted": claimed_label,
        "missing_prediction": prediction is None,
        "invalid_evidence_or_schema": review is not None and not valid,
    }


def summarize(rows):
    eligible = [row for row in rows if row["gold"] in LABELS]
    covered = [row for row in eligible if row["predicted"] != ABSTAIN]
    class_metrics = {}
    confusion = {gold: dict.fromkeys((*LABELS, ABSTAIN), 0) for gold in LABELS}
    for row in eligible:
        confusion[row["gold"]][row["predicted"]] += 1
    for label in LABELS:
        tp = confusion[label][label]
        support = sum(confusion[label].values())
        predicted = sum(counts[label] for counts in confusion.values())
        precision = tp / predicted if predicted else 0
        recall = tp / support if support else None
        class_metrics[label] = {
            "support": support,
            "predicted": predicted,
            "precision": precision,
            "recall": recall,
            "f1": 2 * tp / (predicted + support) if support else None,
        }
    f1_values = [metrics["f1"] for metrics in class_metrics.values() if metrics["support"]]
    return {
        "total": len(rows),
        "eligible": len(eligible),
        "covered": len(covered),
        "coverage": len(covered) / len(eligible) if eligible else None,
        "macro_f1": sum(f1_values) / len(f1_values) if f1_values else None,
        "invalid_evidence_or_schema": sum(row["invalid_evidence_or_schema"] for row in rows),
        "missing_predictions": sum(row["missing_prediction"] for row in rows),
        "non_evaluable_gold": dict(Counter(row["gold"] for row in rows if row["gold"] not in LABELS)),
        "answered_on_non_evaluable_gold": sum(
            row["gold"] not in LABELS and row["predicted"] != ABSTAIN for row in rows
        ),
        "by_class": class_metrics,
        "confusion": confusion,
    }


def run(cases, predictions):
    unexpected = set(predictions) - set(cases)
    if unexpected:
        raise ValueError(f"Predictions reference unknown cases: {', '.join(sorted(unexpected))}")
    rows = [evaluate_case(case, predictions.get(case["id"])) for case in cases.values()]
    return {
        "overall": summarize(rows),
        "by_language": {
            language: summarize([row for row in rows if row["language"] == language])
            for language in sorted({row["language"] for row in rows})
        },
        "errors_and_abstentions": [
            row for row in rows
            if row["predicted"] == ABSTAIN or row["gold"] != row["predicted"]
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--gold-sha256", help="Reject changes to a previously frozen dataset")
    args = parser.parse_args()
    try:
        cases, digest = load_rows(args.gold, args.gold_sha256)
        predictions, _ = load_rows(args.predictions)
        if not cases:
            raise ValueError("Gold dataset is empty")
        result = run(cases, predictions)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps({"gold_sha256": digest, **result}, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
