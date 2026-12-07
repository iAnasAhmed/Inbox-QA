"""Replay canonical synthetic message events with revision ordering."""

from datetime import datetime

ACTORS = {"customer", "human", "bot", "unknown_business", "system"}


def replay_messages(events):
    latest = {}
    for event in events:
        key = event["messageId"]
        revision = event["revision"]
        if key in latest and revision <= latest[key]["revision"]:
            if revision == latest[key]["revision"] and event != latest[key]:
                raise ValueError(f"Conflicting synthetic event for {key} revision {revision}")
            continue
        if event["type"] not in {"message.upsert", "message.delete"}:
            raise ValueError("Unsupported synthetic message event")
        if event["type"] == "message.upsert" and event["actor"] not in ACTORS:
            raise ValueError("Unsupported message author")
        latest[key] = event
    return sorted(
        [
            {"id": event["messageId"], "actor": event["actor"], "at": event["at"], "text": event["text"]}
            for event in latest.values()
            if event["type"] == "message.upsert"
        ],
        key=lambda message: (datetime.fromisoformat(message["at"]), message["id"]),
    )
