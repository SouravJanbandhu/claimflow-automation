"""Smoke test the actual local model on a PDF without touching the demo database."""

import json
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from claims import store  # noqa: E402
from claims.api import app  # noqa: E402

with tempfile.TemporaryDirectory() as folder:
    store.DB = Path(folder) / "test.db"
    with TestClient(app) as client:
        case = (
            client.post(
                "/api/upload",
                files={
                    "file": ("repair.pdf", (root / "examples/repair.pdf").read_bytes())
                },
                data={"key": "synthetic-ai-01", "ai": "true"},
            )
            .raise_for_status()
            .json()
        )
        print(
            json.dumps(
                {
                    k: case[k]
                    for k in (
                        "status",
                        "fields",
                        "net",
                        "trace",
                        "flags",
                        "note",
                        "duration_ms",
                    )
                },
                indent=2,
            )
        )
        assert not case["failed"], "Check the Ollama service and model."
        assert case["status"] == "Ready" and case["net"] == 16000, (
            "Investigate model disagreement."
        )
