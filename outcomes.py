"""Deterministic, workspace-scoped order associations for offline fixtures."""

from datetime import datetime, timedelta


def order_context(workspace_id, thread, records, observed_at, window_days):
    opening = next(message for message in thread["messages"] if message["id"] == thread["openingMessageId"])
    start = datetime.fromisoformat(opening["at"])
    observed = datetime.fromisoformat(observed_at)
    orders = [order for order in records if order["workspaceId"] == workspace_id]
    history = "unknown"
    customer = thread.get("customerKey")
    if customer and thread.get("customerHistoryCoverage") == "complete":
        history = "repeat" if any(
            order["customerKey"] == customer and datetime.fromisoformat(order["placedAt"]) < start
            for order in orders
        ) else "first"

    if thread.get("orderCoverage") != "complete":
        return {"state": "unknown", "customerHistory": history}

    reference = thread.get("orderReference")
    end = min(observed, start + timedelta(days=window_days))
    matches = [
        order for order in orders
        if reference and order["reference"] == reference
        and start <= datetime.fromisoformat(order["placedAt"]) <= end
    ]
    if len(matches) != 1:
        return {"state": "ambiguous" if matches else "no_match", "customerHistory": history}

    order = matches[0]
    state = "placed"
    placed = datetime.fromisoformat(order["placedAt"])
    events = sorted(order["events"], key=lambda event: datetime.fromisoformat(event["at"]))
    for event in events:
        if placed <= datetime.fromisoformat(event["at"]) <= observed:
            state = event["state"]
    return {"state": state, "customerHistory": history, "reference": reference}
