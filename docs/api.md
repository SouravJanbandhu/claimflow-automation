# API guide

[Overview](../README.md) · [Run locally](runbook.md) · [Workflow](workflow.md)

Start the app and open [interactive API documentation](http://127.0.0.1:8765/docs) or [the OpenAPI schema](http://127.0.0.1:8765/openapi.json). Use the synthetic files in [examples](../examples/). The service has no user authentication. Keep it local.

## Send your first claim

Run this example in a Python environment with the project dependencies installed. It generates a fresh invoice and a stable request key, submits the claim twice, and verifies that the second request returns the same case.

```python
from uuid import uuid4
import httpx

client = httpx.Client(base_url="http://127.0.0.1:8765", timeout=320)
invoice = "INV-" + uuid4().hex[:8].upper()
payload = {
    "key": str(uuid4()),
    "ai": False,
    "document": (
        "Policy: MC-2072\nLoss date: 2026-06-14\n"
        f"Invoice: {invoice}\nAmount: 14800\nIncident: glass"
    ),
}
case = client.post("/api/cases", json=payload).raise_for_status().json()
replay = client.post("/api/cases", json=payload).raise_for_status().json()
assert replay["id"] == case["id"]
assert case["status"] == "Ready" and case["net"] == 13300
print(case["id"], case["version"], case["trace"])
```

A lost response and a second invoice are different problems. Retry the **same request key** after a network failure. Reuse that key with different content or a different AI setting and the API returns HTTP 409. A **new key with an existing invoice** creates a separate case flagged for review. A key is optional for JSON intake, but omitting it removes request replay protection.

## Record a human decision

Refresh the workspace and inspect the source and flags before deciding. The example below illustrates the review request for the case above. Run it only after reviewing the fictional claim. Alternatively approve in the UI and retrieve the updated case from the API.

```python
review = {
    "version": case["version"],
    "action": "approve",
    "reason": "Verified invoice, policy and deductible in the demo.",
}
approved = (
    client.post(f"/api/cases/{case['id']}/review", json=review)
    .raise_for_status()
    .json()
)
assert approved["status"] == "Approved"
```

To demonstrate the robot, stop here and follow [the integration steps](runbook.md#integrations). For a direct API simulation, continue below.

```python
entry = {"id": approved["id"], "amount": approved["net"]}
for attempt in range(2):
    receipt = client.post("/api/register", json=entry).raise_for_status().json()
    assert receipt["status"] == "Settled"
ledger = client.get("/api/register").raise_for_status().json()
assert sum(row["id"] == entry["id"] for row in ledger) == 1
client.close()
```

## Endpoint reference

All endpoints return JSON except the browser screens. The path variable `{cid}` is the integer ID. For example, the UI label `CL-00006` represents ID 6.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Verify SQLite access and return the configured model name. This does not probe Ollama. |
| GET | `/api/cases` | List cases newest first, plus metrics and model name. |
| GET | `/api/cases/{cid}` | Read the full case including evidence, latest trace, earlier revisions, events and local drafts. |
| POST | `/api/demo` | Seed six synthetic examples using stable keys. Two cases include sample approvals and one includes a posted settlement. Use a fresh database for the reference scenario. |
| POST | `/api/cases` | Process JSON containing `document`, optional `key` and optional `ai` (default false). |
| POST | `/api/upload` | Accept multipart form fields `file`, `key` and optional `ai`. |
| POST | `/api/cases/{cid}/review` | Send `version`, `action` and a reason of 5–400 characters. Allowed actions are `approve`, `request` and `decline`. |
| POST | `/api/cases/{cid}/revise` | For waiting or exception cases, supply the full updated `document`, current `version` and optional `ai`. Set AI explicitly to retain that mode. |
| POST | `/api/register` | Record an approved case with its integer `id` and exact positive integer `amount`. An identical replay returns the settled case. |
| GET | `/api/register` | Show posted entries including case ID, invoice, net amount and UTC timestamp. |
| GET | `/api/metrics` | Return aggregate counts, net settlement sum and processing latency. |

### Accepted documents

Use one field per line as in [repair.txt](../examples/repair.txt). Keys must be 4–100 characters. Document text must be 5–5,000 characters. Uploads accept UTF-8 TXT or readable, unencrypted text PDFs up to three pages and 1,000,000 bytes. Raw PDF bytes are parsed into text. Scanned pages need OCR before this demo can read them.

| Label | Example | Rule |
| --- | --- | --- |
| Policy | MC-2041 | MC followed by a hyphen and four digits. Must exist in the [sample table](workflow.md#inspect-the-business-rules). |
| Loss date | 2026-06-19 | ISO date in policy year 2026 |
| Invoice | INV-9901 | INV followed by a hyphen and 2–20 letters, digits or hyphens |
| Amount | 18500 | Whole rupees, 1–8 digits, positive with no commas or currency symbol |
| Incident | collision | collision, glass, flood or theft |
| Report | FIR-1234 | Required for theft. FIR followed by a hyphen and 3–10 digits |

### How to interpret a response

- `route` records the last automated routing decision. `status` reflects later human and settlement actions. `net` is an estimate until review and posting.
- `ai` shows whether AI was requested. `failed` indicates a fallback. Read `flags` even when the model returned valid JSON.
- `fields`, `trace` and `note` describe the latest run. `events` records state changes. `outbox` holds local message drafts.
- `version` increases on state changes. If another tab has already reviewed the case, refresh and reconsider the action instead of retrying blindly.

### Failure handling

| Response | What to do |
| --- | --- |
| 200 with Exception | Inspect flags and source text. This is a successful intake with an unresolved issue. |
| 400 or 403 | Use a supported local hostname and same-origin browser requests. |
| 404 | Confirm the numeric case ID and database. |
| 409 | Re-read the current state. Check the version, submission key, allowed action and exact amount. |
| 413 or 422 | Check file size, document format, JSON field types, required values and reason length. |

## Persistence and concurrency

The [SQLite store](../claims/store.py) uses short write transactions. It snapshots invoice history, releases the lock while LangGraph runs, then checks request keys, versions and invoice matches again at commit. Concurrent identical requests may both perform inference but persist one keyed case. A unique invoice constraint in the register and the case ID primary key protect settlement. The register, case update and draft are committed together. The current store scans JSON case records and is intended for small local workloads.
