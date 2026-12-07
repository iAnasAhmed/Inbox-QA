import json
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app import FIXTURE, replay_conversation, timing


def read_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8-sig"))


def main():
    extra = read_json("fixtures/synthetic/phase-zero-development.json")
    expected = read_json("eval/dev/phase-zero-expected-timing.json")
    threads = FIXTURE["conversations"] + extra["conversations"]
    ids = [thread["id"] for thread in threads]
    if len(ids) != 30 or len(set(ids)) != 30 or set(ids) != set(expected):
        raise SystemExit("Expected 30 unique threads with exactly one expectation per thread")

    failures = []
    observed = Counter()
    for thread in threads:
        replayed = replay_conversation(thread, FIXTURE["workspace"]["id"])
        expected_messages = sorted(thread["messages"], key=lambda message: (message["at"], message["id"]))
        if replayed["messages"] != expected_messages:
            failures.append(f"{thread['id']}: replay did not reproduce the source transcript")
        actual = timing(replayed, FIXTURE["observedAt"], FIXTURE["humanReplySlaSeconds"])
        observed[actual["state"]] += 1
        if actual != expected[thread["id"]]:
            failures.append(f"{thread['id']}: expected {expected[thread['id']]}, got {actual}")

    if failures:
        raise SystemExit("\n".join(failures))

    print(f"PASS: {len(threads)} timing cases ({dict(observed)})")
    print(f"Channels: {dict(Counter(thread['channel'] for thread in threads))}")
    print(f"Language labels: {dict(Counter(thread['language'] for thread in threads))}")


if __name__ == "__main__":
    main()
