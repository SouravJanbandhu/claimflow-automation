"""One-worker, stateless synthetic demo. Never proxy the desktop API or n8n UI."""

import asyncio
import secrets
import time
from collections import deque
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from claims.flow import MODEL, workflow

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
ORIGIN = "https://souravjanbandhu.github.io"
HOOK = "http://automation.railway.internal:5678/webhook/claimflow-live"
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ORIGIN],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)
pending = {}
busy = asyncio.Lock()
history = deque()
inference = asyncio.Lock()


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    incident: Literal["collision", "theft", "glass", "flood"]
    amount: int = Field(ge=3000, le=140000)
    report: bool = False
    duplicate: bool = False


class Callback(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ticket: str = Field(min_length=32, max_length=64)
    execution: str = Field(pattern=r"^[0-9]{1,20}$")


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or len(size) > 4 or int(size) > 512:
            return JSONResponse({"detail": "Small JSON requests only."}, 413)
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"detail": "JSON required."}, 415)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
async def health():
    return {"ok": True, "model": MODEL}


def process(case):
    invoice = "INV-" + secrets.token_hex(3).upper()
    doc = f"Policy: MC-2041\nLoss date: 2026-06-19\nInvoice: {invoice}\nAmount: {case.amount}\nIncident: {case.incident}"
    if case.report and case.incident == "theft":
        doc += "\nReport: FIR-1234"
    result = workflow.invoke(
        {"ai": True, "document": doc, "invoices": [invoice] if case.duplicate else []}
    )
    result.pop("invoices", None)
    return result


@app.post("/evaluate")
async def evaluate(body: Callback):
    # Only an active webhook knows its unguessable, single-use capability.
    slot = pending.pop(body.ticket, None)
    if slot is None:
        raise HTTPException(404, "Unknown request")
    slot["execution"] = body.execution
    async with inference:
        return await asyncio.to_thread(process, slot["case"])


async def webhook(ticket, slot):
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(178, connect=6), trust_env=False
    ) as client:
        for wait in (0, 1, 2, 3, 5, 5, 5, 6, 7):
            await asyncio.sleep(wait)
            try:
                r = await client.post(HOOK, json={"ticket": ticket})
                r.raise_for_status()
                return r.json()
            except httpx.HTTPError:
                if "execution" in slot:
                    raise
        raise HTTPException(503, "The workflow is starting. Try again in a minute.")


@app.post("/run")
async def run(case: Scenario, request: Request):
    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Use the ClaimFlow demo.")
    start = time.monotonic()
    while history and history[0] < start - 3600:
        history.popleft()
    if busy.locked() or inference.locked() or (history and start - history[-1] < 5):
        raise HTTPException(429, "One demo is running. Try again shortly.")
    if len(history) >= 40:
        raise HTTPException(429, "Demo capacity reached. Try again later.")
    async with busy:
        history.append(start)
        ticket = secrets.token_urlsafe(30)
        slot = {"case": case}
        pending[ticket] = slot
        try:
            receipt = await asyncio.wait_for(webhook(ticket, slot), timeout=205)
            if isinstance(receipt, list):
                receipt = receipt[0]
            result = receipt["result"]
            if (
                not slot.get("execution")
                or receipt["execution"] != slot["execution"]
                or receipt["queue"] not in ("standard-review", "specialist-review")
            ):
                raise ValueError("Unexpected workflow response")
            if result["failed"]:
                raise HTTPException(
                    503, "The AI service did not finish. Please retry shortly."
                )
            return {
                **receipt,
                "model": MODEL,
                "duration_ms": round(1000 * (time.monotonic() - start)),
            }
        except (
            httpx.HTTPError,
            TimeoutError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
        ) as exc:
            raise HTTPException(
                503, "Live processing is temporarily unavailable. Please retry."
            ) from exc
        finally:
            pending.pop(ticket, None)
