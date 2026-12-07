"""Merge independent labels and adjudications into a gold evaluation file."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

LABELS = {"pass", "partial", "fail", "unknown", "not_applicable"}


def load_labels(path):
    labels = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["id", "label"]:
            raise ValueError(f"{path}: expected id,label columns")
        for row in reader:
            case_id, label = row["id"], row["label"]
            if case_id in labels or label not in LABELS:
                raise ValueError(f"{path}: invalid label or duplicate ID for {case_id}")
            labels[case_id] = label
    return labels


def merge(cases, primary, overlap, resolutions, required_overlap):
    ids = {case["id"] for case in cases}
    if len(cases) != 100 or len(ids) != 100 or set(primary) != ids:
        raise ValueError("Primary labels must cover all 100 unique cases")
    if set(overlap) != required_overlap:
        raise ValueError("Second reviewer must label every case in the assigned overlap")
    disagreements = {case_id for case_id, label in overlap.items() if primary[case_id] != label}
    if set(resolutions) != disagreements:
        raise ValueError("Adjudication must cover exactly these disagreements: " + ", ".join(sorted(disagreements)))
    return [{**case, "label": resolutions.get(case["id"], primary[case["id"]])} for case in cases]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=Path)
    parser.add_argument("overlap", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--adjudicated", type=Path)
    args = parser.parse_args()
    try:
        pack = Path(__file__).resolve().parent
        cases = json.loads((pack / "cases.json").read_text(encoding="utf-8"))
        with (pack / "reviewer-b.csv").open(encoding="utf-8-sig", newline="") as stream:
            assignment = {row["id"] for row in csv.DictReader(stream)}
        rows = merge(cases, load_labels(args.primary), load_labels(args.overlap),
                     load_labels(args.adjudicated) if args.adjudicated else {}, assignment)
        content = (json.dumps(rows, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        with args.output.open("xb") as stream:
            stream.write(content)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    print(hashlib.sha256(content).hexdigest())


if __name__ == "__main__":
    main()
