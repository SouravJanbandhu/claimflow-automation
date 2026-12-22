from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from claims import flow, store
from claims.api import app

DOC = store.sample(2041, 18, 4629, 18500, "collision")
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", tmp_path / "claims.db")
    with TestClient(app) as c:
        yield c


def add(client, doc=DOC, **extra):
    return (
        client.post("/api/cases", json={"document": doc, **extra})
        .raise_for_status()
        .json()
    )


def review(client, c, action="approve"):
    return client.post(
        f"/api/cases/{c['id']}/review",
        json=dict(version=c["version"], action=action, reason="Checked evidence"),
    )


def test_payment_gate(client):
    c = add(client)
    assert c["status"] == "Ready" and c["net"] == 16000
    payment = dict(id=c["id"], amount=c["net"])
    assert client.post("/api/register", json=payment).status_code == 409
    assert review(client, c).json()["status"] == "Approved"
    assert review(client, c, "decline").status_code == 409
    assert (
        client.post("/api/register", json={**payment, "amount": 1}).status_code == 409
    )
    for _ in range(2):
        done = client.post("/api/register", json=payment).json()
        assert done["status"] == "Settled" and len(done["outbox"]) == 2
    assert len(client.get("/api/register").json()) == 1
    assert client.get("/api/metrics").json()["settled"] == 16000


@pytest.mark.parametrize(
    "old,new,flag",
    [
        ("MC-2041", "MC-0000", "Policy not found"),
        ("05-18", "02-30", "Invalid loss"),
        ("2026", "2024", "period"),
        ("18500", "-1", "invalid amount"),
        ("18500", "180000", "limit"),
        ("18500", "50001", "Specialist"),
        ("18500", "2500", "deductible"),
        ("18500", "500.25", "invalid amount"),
        ("collision", "theft", "police report"),
        ("collision", "collision\nAmount: 25000", "ambiguous"),
        ("INV-4629", "", "invalid invoice"),
        ("collision", "hail", "invalid incident"),
    ],
)
def test_exceptions(client, old, new, flag):
    c = add(client, DOC.replace(old, new))
    assert c["status"] == "Exception" and flag in str(c["flags"])
    assert review(client, c).status_code == 409


def test_reopen_and_history(client):
    doc = DOC.replace("collision", "theft")
    c = review(client, add(client, doc), "request").json()
    assert c["status"] == "Waiting"
    url = f"/api/cases/{c['id']}/revise"
    body = dict(version=2, document=doc + "\nReport: FIR-7744")
    new = client.post(url, json=body).json()
    assert new["status"] == "Ready" and new["revisions"][0]["document"] == doc
    assert client.post(url, json=body).status_code == 409
    assert review(client, new, "decline").json()["status"] == "Declined"
    assert review(client, new).status_code == 409


def test_replay(client):
    with ThreadPoolExecutor(max_workers=4) as pool:
        result = list(pool.map(lambda _: add(client, key="same"), range(6)))
    assert len({c["id"] for c in result}) == 1
    assert (
        client.post(
            "/api/cases", json={"document": DOC + "a", "key": "same"}
        ).status_code
        == 409
    )
    assert "Invoice already on file" in add(client)["flags"]
    assert review(client, result[0]).is_success


def test_simultaneous_duplicate(client):
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda _: add(client), range(3)))
    assert sum(c["status"] == "Ready" for c in results) == 1


def test_documents(client):
    def upload(filename, data):
        return client.post(
            "/api/upload",
            files={"file": (filename, data)},
            data={"key": "test-" + filename},
        )

    pdf = upload("claim.pdf", (ROOT / "examples/repair.pdf").read_bytes()).json()
    assert pdf["status"] == "Ready" and pdf["net"] == 16000
    assert upload("text.txt", DOC).json()["status"] == "Ready"
    assert upload("bad.pdf", b"%PDF-corrupt").status_code == 422
    assert upload("large.txt", b"a" * 1000001).status_code == 413
    assert upload("empty.txt", b"").status_code == 422


def test_ai_failure(client, monkeypatch):
    def down(*args):
        raise httpx.ReadTimeout("test")

    monkeypatch.setattr(flow, "ask", down)
    c = add(client, ai=True)
    assert c["failed"] and c["net"] == 16000
    assert review(client, c).status_code == 409
    assert client.get("/api/metrics").json()["fallbacks"] == 1


def test_untrusted_agent(client, monkeypatch):
    responses = iter(
        [
            flow.Intake(
                policy="MC-2041",
                invoice="INV-4629",
                amount=999,
                incident="theft",
                loss_date="2026-05-18",
            ),
            flow.Plan(tool="invoice_history", reason="review"),
            flow.Brief(note="approved"),
        ]
    )
    monkeypatch.setattr(flow, "ask", lambda *args: next(responses))
    c = add(client, DOC.replace("collision", "theft"), ai=True)
    assert c["net"] == 16000 and "disagree: amount" in str(c["flags"])
    assert "police report" in str(c["flags"])
    assert review(client, c).status_code == 409


def test_demo_and_origin(client):
    assert (
        client.post("/api/demo", headers={"Origin": "http://example.org"}).status_code
        == 403
    )
    for _ in range(2):
        assert client.post("/api/demo").json()["metrics"]["total"] == 6
    assert client.get("/health").json()["ok"]
    assert client.get("/api/cases/123").status_code == 404
