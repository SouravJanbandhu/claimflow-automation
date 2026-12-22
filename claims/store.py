"""Short SQLite transactions. A final duplicate check prevents concurrent approvals."""

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .flow import workflow

DB = Path(os.getenv("CLAIM_DB", ".data/claims.db"))


class Conflict(ValueError):
    pass


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


@contextmanager
def tx():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=8)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def init():
    with tx() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS cases (id INTEGER PRIMARY KEY, replay TEXT UNIQUE, body TEXT)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS register (id INTEGER PRIMARY KEY, invoice TEXT UNIQUE, amount INTEGER, booked TEXT)"
        )


def read(db, cid):
    row = db.execute("SELECT body FROM cases WHERE id=?", (cid,)).fetchone()
    if not row:
        raise KeyError(cid)
    return json.loads(row[0])


def all_cases(db):
    return [
        json.loads(row[0])
        for row in db.execute("SELECT body FROM cases ORDER BY id DESC")
    ]


def save(db, c, action, detail, message=None):
    c["version"] += 1
    c["events"].append(dict(at=now(), action=action, detail=detail))
    if message:
        c["outbox"].append(dict(at=now(), text=message))
    db.execute("UPDATE cases SET body=? WHERE id=?", (json.dumps(c), c["id"]))
    return c


def prior(db, key, doc, ai):
    row = db.execute("SELECT id FROM cases WHERE replay=?", (key,)).fetchone()
    if row:
        case = read(db, row[0])
        if doc != case["original"] or ai != case["original_ai"]:
            raise Conflict("This submission key belongs to a different request.")
        return case


def invoices(db, exclude):
    return [
        c["fields"]["invoice"]
        for c in all_cases(db)
        if c["id"] != exclude
        and c["status"] != "Declined"
        and c["fields"].get("invoice")
    ]


def submit(doc, ai, key=None, cid=None, version=None):
    with tx() as db:
        existing = prior(db, key, doc, ai)
        if existing:
            return existing
        if cid is not None:
            check_version(read(db, cid), version, ["Waiting", "Exception"])
        history = invoices(db, cid)
    start = time.monotonic()
    data = workflow.invoke({"document": doc, "ai": ai, "invoices": history})
    data.pop("invoices")
    data["duration_ms"] = round(1000 * (time.monotonic() - start), 1)
    with tx() as db:
        existing = prior(db, key, doc, ai)
        if existing:
            return existing
        if cid is None:
            cid = db.execute("INSERT INTO cases (replay) VALUES (?)", (key,)).lastrowid
            c = dict(
                id=cid,
                original=doc,
                original_ai=ai,
                created=now(),
                version=0,
                events=[],
                outbox=[],
                revisions=[],
            )
        else:
            c = read(db, cid)
            check_version(c, version, ["Waiting", "Exception"])
            c["revisions"].append(
                {
                    k: c[k]
                    for k in ["document", "flags", "fields", "trace", "note", "status"]
                }
            )
        # Ignore the new row (no body yet) during the second lookup.
        current = [
            json.loads(row[0])
            for row in db.execute("SELECT body FROM cases WHERE id<>?", (cid,))
        ]
        inv = data["fields"].get("invoice")
        if (
            inv
            and any(
                x["fields"].get("invoice") == inv and x["status"] != "Declined"
                for x in current
            )
            and "Invoice already on file" not in data["flags"]
        ):
            data["flags"].append("Invoice already on file")
            data["route"] = "Exception"
            data["note"] = "Concurrent invoice match. Check history."
            data["trace"].append(
                dict(stage="Commit check", detail="Duplicate detected")
            )
        c.update(data, status=data["route"])
        return save(
            db,
            c,
            "Reprocessed" if c["version"] else "Submitted",
            c["status"] + " • " + ("; ".join(c["flags"]) or "Checks passed"),
        )


def check_version(c, version, allowed):
    if c["version"] != version or c["status"] not in allowed:
        raise Conflict("Action unavailable or case changed. Refresh the queue.")


def decide(cid, version, action, reason):
    with tx() as db:
        c = read(db, cid)
        check_version(c, version, ["Ready", "Exception"])
        if action == "approve":
            if c["flags"] or not c["net"] or c["status"] != "Ready":
                raise Conflict("Resolve all exceptions before approval.")
            # A later duplicate must not block the first submission.
            for row in all_cases(db):
                if (
                    row["id"] != cid
                    and row["fields"].get("invoice") == c["fields"]["invoice"]
                    and (
                        row["status"] in ["Approved", "Settled"]
                        or (row["id"] < cid and row["status"] != "Declined")
                    )
                ):
                    raise Conflict("Duplicate invoice. Review the original case.")
            c["status"] = "Approved"
            message = "Review completed. Simulated payment queued."
        elif action == "request":
            c["status"] = "Waiting"
            message = "Additional evidence requested. " + reason
        elif action == "decline":
            c["status"] = "Declined"
            message = "Your claim has been declined after human review. " + reason
        else:
            raise Conflict("Unknown review action")
        return save(db, c, c["status"], reason, message)


def post(cid, amount):
    with tx() as db:
        c = read(db, cid)
        if c["status"] not in ("Approved", "Settled") or c["net"] != amount:
            raise Conflict("Register requires an approved case and exact net amount.")
        if c["status"] == "Settled":
            return c
        db.execute(
            "INSERT INTO register VALUES (?,?,?,?)",
            (cid, c["fields"]["invoice"], amount, now()),
        )
        c["status"] = "Settled"
        return save(
            db,
            c,
            "Settled",
            f"Demo register • PAY-{cid:05} • INR {amount:,}",
            f"Simulated payment recorded. Reference PAY-{cid:05}.",
        )


def metrics(cases):
    n = len(cases)
    return dict(
        total=n,
        ready=sum(c["status"] == "Ready" for c in cases),
        exceptions=sum(c["status"] in ("Exception", "Waiting") for c in cases),
        settled=sum(c["net"] for c in cases if c["status"] == "Settled"),
        approved=sum(c["status"] == "Approved" for c in cases),
        ai_runs=sum(c["ai"] for c in cases),
        fallbacks=sum(c["failed"] for c in cases),
        avg_ms=round(sum(c["duration_ms"] for c in cases) / max(n, 1), 1),
        first_pass=sum(c["events"][0]["detail"].startswith("Ready") for c in cases),
    )


def sample(policy, day, invoice, amount, incident):
    return f"Policy: MC-{policy}\nLoss date: 2026-05-{day:02}\nInvoice: INV-{invoice}\nAmount: {amount}\nIncident: {incident}"


def seed():
    scenarios = [
        (2050, 3, 8121, 8700, "glass"),
        (2064, 7, 8233, 36200, "flood"),
        (2098, 9, 8244, 72500, "collision"),
        (2035, 12, 8281, 23000, "theft"),
        (2072, 15, 8312, 12800, "glass"),
        (2041, 17, 8339, 28400, "collision"),
    ]
    for num, args in enumerate(scenarios):
        c = submit(sample(*args), False, "sample-" + str(num))
        if num < 2 and c["status"] == "Ready":
            c = decide(c["id"], 1, "approve", "Sample reviewer verified repair bill")
            if num == 0:
                post(c["id"], c["net"])
