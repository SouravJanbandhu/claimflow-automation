"""Public gateway contracts. No live inference or network required for these checks."""

from fastapi.testclient import TestClient

from cloud import gateway

HEADERS = {"Origin": gateway.ORIGIN}
CASE = {"incident": "collision", "amount": 18500}


def test_no_public_admin_or_desktop_api():
    with TestClient(gateway.app) as client:
        for path in (
            "/docs",
            "/api/cases",
            "/api/register",
            "/api/demo",
            "/rest/workflows",
            "/v1/chat/completions",
        ):
            assert client.get(path).status_code == 404
        assert client.post("/run", json=CASE).status_code == 403
        assert (
            client.post(
                "/run", headers=HEADERS, json={**CASE, "document": "arbitrary"}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/run", headers=HEADERS, json={**CASE, "amount": 10000000}
            ).status_code
            == 422
        )
        assert (
            client.post("/run", headers=HEADERS, json={"prompt": "x" * 600}).status_code
            == 413
        )
        assert (
            client.post(
                "/evaluate", json={"ticket": "A" * 40, "execution": "11"}
            ).status_code
            == 404
        )


def test_ephemeral_single_use_ticket(monkeypatch):
    monkeypatch.setattr(
        gateway, "process", lambda case: {"route": "Ready", "failed": False, "ai": True}
    )

    async def webhook(ticket, slot):
        callback = gateway.Callback(ticket=ticket, execution="21")
        result = await gateway.evaluate(callback)
        assert ticket not in gateway.pending
        return {"result": result, "queue": "standard-review", "execution": "21"}

    monkeypatch.setattr(gateway, "webhook", webhook)
    gateway.history.clear()
    with TestClient(gateway.app) as client:
        response = client.post("/run", headers=HEADERS, json=CASE)
        assert response.status_code == 200 and response.json()["execution"] == "21"
        assert client.post("/run", headers=HEADERS, json=CASE).status_code == 429
        assert not gateway.pending
    gateway.history.clear()


def test_failed_inference_never_becomes_live_result(monkeypatch):
    async def failed(ticket, slot):
        slot["execution"] = "2"
        return {
            "result": {"failed": True},
            "queue": "specialist-review",
            "execution": "2",
        }

    monkeypatch.setattr(gateway, "webhook", failed)
    gateway.history.clear()
    with TestClient(gateway.app) as client:
        assert client.post("/run", headers=HEADERS, json=CASE).status_code == 503
        assert not gateway.pending
    gateway.history.clear()
