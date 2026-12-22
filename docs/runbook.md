# Running ClaimFlow locally

[Overview](../README.md) · [Workflow guide](workflow.md) · [API reference](api.md)

## Start the demo

On Windows with Python 3.14 installed, double-click **Start ClaimFlow.cmd**. It creates a project virtual environment and downloads the Python dependencies on first launch. Leave the window open and visit [the workspace](http://127.0.0.1:8765). Press Ctrl+C in the terminal to stop.

Alternatively, open a terminal in the repository root. On macOS or Linux, create and activate a Python 3.14 environment.

```sh
python3.14 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell the equivalent commands are `py -3.14 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`. From the activated environment, run the following commands.

```sh
python -m pip install -r requirements.txt
python -m uvicorn claims.api:app --host 127.0.0.1 --port 8765
```

Or use `docker compose up --build` for the rules-based demo. Both start at the same URL. Choose one at a time. The local database persists under `.data` or in the Compose volume. Set `CLAIM_DB` to a new filename before launch for an empty queue.

## Three-minute walkthrough

1. On an empty queue select **Load demo cases**. Inspect a case in **Workflow**, **Source** and **Activity**.
2. Select **New claim** and attach [repair.pdf](../examples/repair.pdf). Leave AI off for a quick first run. The estimate is ₹16,000 after a ₹2,500 deductible. Verify the invoice and approve with a reason.
3. Click **Record demo payment** and inspect the finance register and outbox. For browser automation instead of the button, use the robot below.
4. Submit the same PDF again. The duplicate must enter **Exception** and have no approval action.
5. Open Mira Das's seeded theft case. Request the missing police report. Select **Update evidence** and append a new line containing `Report: FIR-1234`. Reprocess, inspect the prior document in **Source** and review the new route.
6. Open **Monitoring** to see first-pass outcomes, exception reasons, latency and fallbacks.

## Run the agents

The default is an explicit rules-only path with no model call. For the AI path run Ollama with `qwen3:4b` installed on the same machine as the native Python service. Use `ollama pull qwen3:4b` only if missing. Start the Ollama app or use `ollama serve`. The defaults are `OLLAMA_URL=http://127.0.0.1:11434` and `CLAIM_MODEL=qwen3:4b`. Set overrides before launching the API. For isolated container demos the host loopback model is unavailable unless you configure a reachable private service.

Choose **New claim**, keep the generated unique invoice number and tick **Use local AI agents**. Allow time for three local inferences. A missing model, timeout or invalid response forces an exception. Once restored, update evidence and run again. [A recorded PDF run](sample-ai-trace.json) shows the actual input fields, route, note and processing time.

```mermaid
flowchart LR
    In[PDF / TXT / API / n8n] --> A[Intake agent + parser]
    A --> B[Policy lookup]
    B --> C[Investigation agent]
    C --> D{First tool}
    D --> H[Invoice history]
    D --> P[Police report]
    D --> S[Specialist threshold]
    H --> G[Remaining mandatory controls]
    P --> G
    S --> G
    G --> N[Handoff agent]
    N --> Q[(SQLite queue)]
    Q --> R{Human review}
    R -->|More evidence| A
    R -->|Decline| O[Local outbox]
    R -->|Approve clear case| F[Finance UI or robot]
    F --> L[(Demo register)]
    L --> O
```

The model cross-checks labelled source text, selects the first investigation tool and writes a reviewer brief. The application always executes every mandatory check. It never uses generated text as a payment instruction. Inputs are limited to standard labelled documents, not arbitrary correspondence or scanned images.

## Integrations

- **n8n**. Run `docker compose --profile integration up --build`. Open [n8n](http://127.0.0.1:5678), complete local setup, import [the workflow](../integrations/n8n.json) and execute the manual trigger. It sends an idempotent synthetic request to `http://claims:8765/api/cases`. Refresh the workspace. For webhook testing listen for a test event at `POST /webhook-test/claimflow` on n8n and send the JSON below. The integration returns a queue receipt and retries HTTP failures. Reuse a key only for the same input.
- **Browser RPA**. Install the development dependencies. Run `python robot.py --channel chrome` with Chrome installed, or install Playwright Chromium and run `python robot.py`. The robot processes **all** approved demo cases through the finance form. It verifies each receipt. Re-running skips settled cases.
- **API**. See [interactive docs](http://127.0.0.1:8765/docs), [health](http://127.0.0.1:8765/health) and [metrics](http://127.0.0.1:8765/api/metrics). Send the following JSON to `POST /api/cases` for direct intake.
- **Microsoft templates**. [Logic Apps definition](../integrations/logic-app.json) and [Power Automate custom connector](../integrations/power-automate.swagger.json) are design examples for a protected gateway. Neither was deployed. See [delivery notes](delivery.md) for prerequisites.

```json
{
  "key": "demo-intake-5101",
  "ai": false,
  "document": "Policy: MC-2072\nLoss date: 2026-06-14\nInvoice: INV-5101\nAmount: 14800\nIncident: glass"
}
```

## Reproduce the tests

```sh
python -m pip install -r dev.txt
ruff check .
ruff format --check .
python -m pytest -q
python scripts/benchmark.py
python scripts/live_ai.py
```

The last command needs a running model. The other tests run offline after installation. For a full browser test start a **disposable** server on port 18765 with a fresh CLAIM_DB path, then run `python scripts/browser_test.py --channel chrome`. It creates cases and posts approved demo payments. The [GitHub Actions workflow](../.github/workflows/verify.yml) builds and deploys the application and n8n workflow to disposable runner-local staging, exercises the UI and tears down staging. No cloud account or permanent hosting is configured.

See [delivery notes, evaluation and limitations](delivery.md) for test evidence, risks, pilot metrics and setup boundaries.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Port 8765 is already in use | Use a single launch method. Stop the native service with Ctrl+C or run `docker compose --profile integration down` from the project directory. Named volumes persist. |
| AI fallback appears | Confirm Ollama is running, `ollama list` includes the selected model and the API process can reach the configured URL. Restart the API after changing environment variables. Reprocess the evidence after recovery. |
| A PDF opens as an exception | Inspect **Source** for missing or repeated labels. Use the sample text PDF. A scanned image has no readable text layer. |
| n8n cannot resolve `claims` | Use the integration Compose profile so both containers share the service network. The native Python process and container have different loopback addresses. |
| n8n returns the same ID | The manual trigger uses the stable key `n8n-test-9710`. A new independent test needs both a new key and a new invoice number. |
| The robot posts zero entries | Check for **Approved** cases. Ready cases still need a human decision. Settled cases are skipped on replay. |
| The dashboard is empty after changing launch method | Native and Compose installations use separate stores. Load the sample set in the current database. |
