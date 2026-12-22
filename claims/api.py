"""Loopback demo API. No real payments, policyholders or external messages."""

import io
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader

from . import store
from .flow import MODEL

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def life(app):
    store.init()
    yield


app = FastAPI(title="ClaimFlow • motor claims lab", lifespan=life)


@app.middleware("http")
async def local(req: Request, call_next):
    # No cross-origin browser writes or arbitrary Host headers by default.
    if req.url.hostname not in {
        "localhost",
        "127.0.0.1",
        "testserver",
        "host.docker.internal",
        "host.containers.internal",
        "claims",
    }:
        return JSONResponse({"detail": "Unrecognised host"}, 400)
    if (
        req.method != "GET"
        and "origin" in req.headers
        and urlsplit(req.headers["origin"]).netloc != req.headers["host"]
    ):
        return JSONResponse({"detail": "Cross-origin request blocked"}, 403)
    response = await call_next(req)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.exception_handler(store.Conflict)
def conflict(req, exc):
    return JSONResponse({"detail": str(exc)}, 409)


@app.exception_handler(KeyError)
def missing(req, exc):
    return JSONResponse({"detail": "Case not found"}, 404)


class Body(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Intake(Body):
    document: str = Field(min_length=5, max_length=5000)
    ai: bool = False
    key: str | None = Field(default=None, min_length=4, max_length=100)


class Revision(Body):
    document: str = Field(min_length=5, max_length=5000)
    version: int
    ai: bool = False


class Decision(Body):
    version: int
    action: Literal["approve", "request", "decline"]
    reason: str = Field(min_length=5, max_length=400)


class Payment(Body):
    id: int
    amount: int = Field(gt=0, strict=True)


@app.get("/health")
def health():
    with store.tx() as db:
        db.execute("SELECT count(*) FROM cases")
    return {"ok": True, "model": MODEL}


@app.get("/api/cases")
def listing():
    with store.tx() as db:
        cases = store.all_cases(db)
    return {"cases": cases, "metrics": store.metrics(cases), "model": MODEL}


@app.get("/api/metrics")
def monitor():
    return listing()["metrics"]


@app.post("/api/demo")
def demo():
    store.seed()
    return listing()


@app.post("/api/cases")
def create(body: Intake):
    return store.submit(body.document, body.ai, body.key)


@app.post("/api/upload")
def upload(
    file: UploadFile,
    ai: bool = Form(False),
    key: str = Form(min_length=4, max_length=100),
):
    raw = file.file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise HTTPException(413, "Upload a file under 1 MB.")
    try:
        if raw.startswith(b"%PDF-"):
            pdf = PdfReader(io.BytesIO(raw))
            if pdf.is_encrypted or len(pdf.pages) > 3:
                raise ValueError
            text = "\n".join(p.extract_text() for p in pdf.pages)
        elif (file.filename or "").lower().endswith(".txt"):
            text = raw.decode("utf-8-sig")
        else:
            raise ValueError
        if "\x00" in text or not 5 <= len(text.strip()) <= 5000:
            raise ValueError
    except Exception as exc:
        raise HTTPException(
            422,
            "Use a readable text PDF (up to 3 pages) or UTF-8 TXT, 5–5,000 characters. No scans.",
        ) from exc
    return store.submit(text.strip(), ai, key)


@app.get("/api/cases/{cid}")
def detail(cid: int):
    with store.tx() as db:
        return store.read(db, cid)


@app.post("/api/cases/{cid}/revise")
def revise(cid: int, body: Revision):
    return store.submit(body.document, body.ai, cid=cid, version=body.version)


@app.post("/api/cases/{cid}/review")
def decide(cid: int, body: Decision):
    return store.decide(cid, body.version, body.action, body.reason)


@app.post("/api/register")
def register(body: Payment):
    return store.post(body.id, body.amount)


@app.get("/api/register")
def ledger():
    with store.tx() as db:
        return [
            dict(id=i, invoice=v, amount=a, booked=b)
            for i, v, a, b in db.execute("SELECT * FROM register ORDER BY booked DESC")
        ]


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
