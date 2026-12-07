import argparse
import json
import sqlite3
from contextlib import closing
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from ingest import replay_messages
from outcomes import order_context
from scoring import DIMENSIONS, STATUSES, valid_review

ROOT = Path(__file__).resolve().parent
FIXTURE = json.loads((ROOT / "fixtures/synthetic/phase-zero.json").read_text(encoding="utf-8-sig"))
EVENT_DATA = json.loads((ROOT / "fixtures/synthetic/message-events.json").read_text(encoding="utf-8"))
ORDER_DATA = json.loads((ROOT / "fixtures/synthetic/orders.json").read_text(encoding="utf-8-sig"))
DB = ROOT / "phase-zero.local.sqlite3"


def timing(thread, observed_at, sla):
    if thread["openingCoverage"] != "complete" or thread["outboundCoverage"] != "complete":
        return {"state": "unknown"}
    opening = next(message for message in thread["messages"] if message["id"] == thread["openingMessageId"])
    start = datetime.fromisoformat(opening["at"])
    for message in sorted(thread["messages"], key=lambda item: (datetime.fromisoformat(item["at"]), item["id"])):
        elapsed = int((datetime.fromisoformat(message["at"]) - start).total_seconds())
        if elapsed < 0:
            continue
        if message["actor"] == "unknown_business":
            return {"state": "unknown"}
        if message["actor"] == "human":
            return {"state": "answered", "seconds": elapsed, "sla": "met" if elapsed <= sla else "missed"}
    age = int((datetime.fromisoformat(observed_at) - start).total_seconds())
    return {"state": "unanswered", "seconds": age, "sla": "missed" if age > sla else "pending"}


def verified_review(thread, fixture):
    opening = next(message for message in thread["messages"] if message["id"] == thread["openingMessageId"])
    started = datetime.fromisoformat(opening["at"])
    policies = {
        snapshot["id"] for snapshot in fixture["policySnapshots"]
        if datetime.fromisoformat(snapshot["validFrom"]) <= started < datetime.fromisoformat(snapshot["validUntil"])
    }
    review = thread.get("review")
    return review if valid_review(review, thread, policies) else None


def replay_conversation(thread, workspace_id):
    return {**thread, "messages": replay_messages(EVENT_DATA[workspace_id][thread["id"]])}


def summarize_conversation(thread, fixture):
    workspace_id = fixture["workspace"]["id"]
    thread = replay_conversation(thread, workspace_id)
    link = ORDER_DATA["conversationLinks"].get(workspace_id, {}).get(thread["id"], {})
    review = verified_review(thread, fixture)
    return {
        **thread,
        "review": review,
        "reviewRequired": "review" in thread and review is None,
        "timing": timing(thread, fixture["observedAt"], fixture["humanReplySlaSeconds"]),
        "orderContext": order_context(
            workspace_id, {**thread, **link}, ORDER_DATA["orders"], fixture["observedAt"], ORDER_DATA["windowDays"]
        ),
    }


class Handler(BaseHTTPRequestHandler):
    fixture = FIXTURE
    database_path = DB

    def respond(self, status, body, content_type="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, data):
        self.respond(status, json.dumps(data, ensure_ascii=False).encode())

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.respond(200, (ROOT / "web/index.html").read_bytes(), "text/html; charset=utf-8")
            return
        if path != "/api/demo":
            self.json(404, {"error": "Not found"})
            return
        with closing(sqlite3.connect(self.database_path)) as database, database:
            overrides = database.execute("SELECT thread, dimension, status, reason FROM overrides").fetchall()
        self.json(200, {
            **self.fixture,
            "conversations": [
                summarize_conversation(thread, self.fixture)
                for thread in self.fixture["conversations"]
            ],
            "overrides": [{"thread": thread, "dimension": dimension, "status": status, "reason": reason}
                          for thread, dimension, status, reason in overrides],
        })

    def do_POST(self):
        if urlsplit(self.path).path != "/api/override":
            self.json(404, {"error": "Not found"})
            return
        if self.headers.get_content_type() != "application/json":
            self.json(415, {"error": "Expected JSON"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError
            body = json.loads(self.rfile.read(length))
            thread, dimension, status, reason = (body[key] for key in ("thread", "dimension", "status", "reason"))
            if not all(isinstance(value, str) for value in (thread, dimension, status, reason)):
                raise ValueError
            record = next(item for item in self.fixture["conversations"] if item["id"] == thread)
            if dimension not in DIMENSIONS or status not in STATUSES or not 1 <= len(reason.strip()) <= 500:
                raise ValueError
            record = replay_conversation(record, self.fixture["workspace"]["id"])
            review = verified_review(record, self.fixture)
            if not review or not any(item["dimension"] == dimension for item in review["findings"]):
                raise ValueError
        except (KeyError, TypeError, ValueError, StopIteration):
            self.json(400, {"error": "Invalid override"})
            return
        with closing(sqlite3.connect(self.database_path)) as database, database:
            database.execute(
                "INSERT INTO overrides VALUES (?, ?, ?, ?) "
                "ON CONFLICT(thread, dimension) DO UPDATE SET status=excluded.status, reason=excluded.reason",
                (thread, dimension, status, reason.strip()),
            )
        self.json(200, {"ok": True})


def serve(workspace, port):
    class WorkspaceHandler(Handler):
        pass

    if workspace == "demo-store-two":
        fixture_path = ROOT / "fixtures/synthetic/phase-one-workspace-two.json"
        WorkspaceHandler.fixture = json.loads(fixture_path.read_text(encoding="utf-8-sig"))
        WorkspaceHandler.database_path = ROOT / "phase-one-workspace-two.local.sqlite3"

    with closing(sqlite3.connect(WorkspaceHandler.database_path)) as database, database:
        database.execute("CREATE TABLE IF NOT EXISTS overrides (thread TEXT, dimension TEXT, status TEXT, "
                         "reason TEXT, PRIMARY KEY(thread, dimension))")
    with ThreadingHTTPServer(("127.0.0.1", port), WorkspaceHandler) as server:
        print(f"http://127.0.0.1:{port} ({workspace})", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run a synthetic Inbox QA workspace locally.")
    parser.add_argument("--workspace", choices=("demo-store", "demo-store-two"), default="demo-store")
    parser.add_argument("--port", type=int)
    options = parser.parse_args()
    serve(options.workspace, options.port or (8765 if options.workspace == "demo-store" else 8766))
