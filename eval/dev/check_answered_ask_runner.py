"""Smoke-test metrics and evidence handling with scripted expectations."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures/synthetic/phase-zero.json"
RUNNER = ROOT / "eval/score_answered_ask.py"


def main():
    seed = json.loads(FIXTURE.read_text(encoding="utf-8-sig"))["conversations"][0]
    rows, predictions = [], []
    scenarios = [
        ("pass", "pass"), ("partial", "partial"), ("fail", "unknown"),
        ("fail", "invalid"), ("pass", None), ("unknown", "pass"),
    ]
    for index, (gold, produced) in enumerate(scenarios):
        identifier = f"smoke-{index}"
        rows.append({
            "id": identifier,
            "label": gold,
            "language": "ar-EG" if index < 3 else "mixed",
            "channel": "instagram",
            "messages": seed["messages"],
            "applicablePolicyIds": ["catalog-2026-12-07"],
        })
        if produced is None:
            continue
        review = deepcopy(seed["review"])
        review["findings"][0]["status"] = "fail" if produced == "invalid" else produced
        if produced == "invalid":
            review["findings"][0]["messageIds"] = ["unknown-message"]
        predictions.append({"id": identifier, "review": review})

    with TemporaryDirectory() as folder:
        gold_path = Path(folder) / "gold.json"
        predictions_path = Path(folder) / "predictions.json"
        gold_path.write_text(json.dumps(rows), encoding="utf-8")
        predictions_path.write_text(json.dumps(predictions), encoding="utf-8")
        command = [sys.executable, str(RUNNER), str(gold_path), str(predictions_path)]
        report = json.loads(subprocess.check_output(command))
        overall = report["overall"]
        assert overall["total"] == 6 and overall["eligible"] == 5
        assert overall["covered"] == 2 and overall["coverage"] == 0.4
        assert overall["by_class"]["pass"]["recall"] == 0.5
        assert overall["by_class"]["fail"]["recall"] == 0
        assert abs(overall["macro_f1"] - 5 / 9) < 1e-12
        assert overall["invalid_evidence_or_schema"] == 1 and overall["missing_predictions"] == 1
        assert overall["answered_on_non_evaluable_gold"] == 1
        assert report["by_language"]["mixed"]["covered"] == 0

        subprocess.run([*command, "--gold-sha256", report["gold_sha256"]], check=True, capture_output=True)
        gold_path.write_text(gold_path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        changed = subprocess.run([*command, "--gold-sha256", report["gold_sha256"]], capture_output=True)
        assert changed.returncode != 0 and b"SHA-256 mismatch" in changed.stderr

    print("PASS: metrics, abstentions, invalid citations, language slices, and frozen-file verification")


if __name__ == "__main__":
    main()
