"""Validate the closed schema used by offline QA replays."""

DIMENSIONS = {"answered_ask", "correctness", "next_step", "tone"}
STATUSES = {"pass", "partial", "fail", "unknown", "not_applicable"}
FINDING_FIELDS = {"dimension", "status", "reason", "messageIds", "policyIds"}


def valid_review(review, thread, applicable_policies):
    if not isinstance(review, dict) or set(review) != {"scorer", "findings"}:
        return False
    findings = review["findings"]
    if review["scorer"] != "synthetic-replay-v1" or not isinstance(findings, list) or len(findings) != len(DIMENSIONS):
        return False
    message_ids = {message["id"] for message in thread["messages"]}
    dimensions = set()
    for finding in findings:
        if not isinstance(finding, dict) or set(finding) != FINDING_FIELDS:
            return False
        dimension, status, reason = (finding[key] for key in ("dimension", "status", "reason"))
        if not all(isinstance(value, str) for value in (dimension, status, reason)):
            return False
        if dimension not in DIMENSIONS or dimension in dimensions or status not in STATUSES or not reason.strip():
            return False
        for field, allowed_ids in (("messageIds", message_ids), ("policyIds", applicable_policies)):
            ids = finding[field]
            if not isinstance(ids, list) or not all(isinstance(value, str) and value in allowed_ids for value in ids):
                return False
        if status in {"pass", "partial", "fail"} and not finding["messageIds"]:
            return False
        if dimension == "correctness" and status in {"pass", "partial", "fail"} and not finding["policyIds"]:
            return False
        dimensions.add(dimension)
    return True
