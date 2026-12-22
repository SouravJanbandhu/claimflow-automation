# ClaimFlow

**Motor insurance claims automation with human review**

[![Staging checks](https://github.com/Angaarpotta/claimflow-automation/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Angaarpotta/claimflow-automation/actions/workflows/verify.yml)
[Walkthrough](docs/workflow.md) · [Setup](docs/runbook.md) · [API](docs/api.md) · [Test evidence](docs/delivery.md)

A repair shop submits a bill for ₹18,500. Which policy covers it? Has someone already submitted the invoice? How much would remain after the deductible? ClaimFlow puts the evidence, calculations and outstanding questions in one place so a reviewer can make a decision.

![ClaimFlow dashboard showing six fictional claims, a review queue and a selected case with its estimated settlement](docs/workspace.png)

> **Local demonstration with fictional data.** All policy rules are invented. Payments and messages stay in the demo. This independent project has no insurer affiliation.

## See a claim through to settlement

| Step | What happens in the [sample repair case](examples/repair.pdf) |
| --- | --- |
| **1 · Intake** | Read the invoice, policy number, loss date, amount and incident type from the document. |
| **2 · Verification** | Find policy `MC-2041`, check its dates and limit, then subtract the ₹2,500 deductible. |
| **3 · Investigation** | Check invoice history, theft evidence and the specialist threshold. A duplicate stops approval. |
| **4 · Review** | A person inspects the evidence and can approve a clear case, ask for more information or decline with a reason. |
| **5 · Settlement** | The finance form or browser robot records the approved ₹16,000 once. The case history and local outbox update together. |

**What if evidence is missing?** [Follow a theft claim through the exception queue](docs/workflow.md) with screenshots, or [inspect a recorded local AI run](docs/sample-ai-trace.json).

## Run it locally

Clone this repository, then start the demo with Docker Compose.

```sh
git clone https://github.com/Angaarpotta/claimflow-automation.git
cd claimflow-automation
docker compose up --build
```

Open [127.0.0.1:8765](http://127.0.0.1:8765) on that computer and select **Load demo cases**. Choose **New claim** and upload [repair.pdf](examples/repair.pdf). Submit it again with a new request to see the duplicate check.

**Windows with Python 3.14** · Double-click `Start ClaimFlow.cmd` in the downloaded project folder for the native version. The [setup guide](docs/runbook.md) covers macOS, Linux, n8n, the browser robot and local AI.

## Where AI fits

The default workflow runs offline after installation. In optional AI mode, three LangGraph roles use a local Qwen model through Ollama. They cross-check document fields, choose the first investigation step and draft a reviewer brief. Every required check still runs. If the model is unavailable or its extraction disagrees with the source, the case goes to manual review.

| Component | Responsibility |
| --- | --- |
| [LangGraph and Python](claims/flow.py) | Route the case and enforce mandatory checks |
| [FastAPI](claims/api.py) and [SQLite](claims/store.py) | Accept submissions, preserve revisions and protect against duplicate settlement |
| [n8n](integrations/n8n.json) | Submit a request from a manual trigger or webhook and return a queue receipt |
| [Playwright](robot.py) | Enter approved payments through a separate simulated finance screen |
| [GitHub Actions](.github/workflows/verify.yml) | Test the code, deploy temporary containers and exercise the browser and n8n |

## Evidence and limits

The local suite passed **20 automated tests**. A separate replay matched **100 of 100 expected routes** across five repeated scenarios. This tests deterministic rules. It does not measure model accuracy or real-world savings. The [evaluation notes](docs/delivery.md) explain the initial PDF discrepancy, test boundaries and proposed pilot metrics.

The demo accepts labelled text and text-based PDFs. It has no OCR, sign-in system or real payout connection. The Azure Logic Apps and Power Automate files are undeployed templates. Keep the app on localhost and use synthetic documents only.
