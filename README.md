# ClaimFlow | Motor insurance claims automation

**[Open the live demo →](https://souravjanbandhu.github.io/claimflow-automation/)** &nbsp; · &nbsp; **No account or installation needed**

[![Browser demo](https://github.com/SouravJanbandhu/claimflow-automation/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/SouravJanbandhu/claimflow-automation/actions/workflows/pages.yml)
[![Staging checks](https://github.com/SouravJanbandhu/claimflow-automation/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/SouravJanbandhu/claimflow-automation/actions/workflows/verify.yml)

ClaimFlow helps an insurance reviewer answer three questions. **Is the evidence complete? What would the policy pay? What needs a human decision?** The application reads a claim, checks it against a fictional motor policy, explains the result and tracks the case through review and simulated settlement.

A reviewer can see the source document, the checks that ran, the amount calculation and the history of decisions in one workspace. Every approval and decline needs a person to give a reason.

[![Open the live ClaimFlow workspace with six fictional claims](docs/browser-demo.png)](https://souravjanbandhu.github.io/claimflow-automation/)

## Run a live AI claim

1. Open the [workspace](https://souravjanbandhu.github.io/claimflow-automation/), choose **Run live AI**, and select **Run agents** for the default ₹18,500 collision.
2. The new case opens in **Workflow**. Check the n8n execution number, model name, investigation tool, mandatory checks and review queue. The policy deductible is ₹2,500, leaving a ₹16,000 estimate.
3. Try the duplicate switch or choose theft without a police report. The specialist queue should receive the flagged case. Inspect **Assessment** for the reason before deciding.

Only the incident category, whole-rupee amount and two scenario switches go to the [Railway services](cloud/README.md). The gateway creates a fictional invoice. Private n8n and Qwen services run the workflow with LangGraph. Each successful request uses fresh inference. The trial has limited capacity and the first request after idle time may take longer. If unavailable, the UI reports an error and the browser walkthrough remains usable.

## Try the reviewer’s job in 60 seconds

Open the **[live workspace](https://souravjanbandhu.github.io/claimflow-automation/)** and select **Start walkthrough**. The guide follows Mira Das, whose ₹23,000 theft claim is missing a police report number.

1. **Request evidence.** See why approval is unavailable. Confirm the suggested request and the case moves to **Waiting**.
2. **Add the report.** The walkthrough supplies a fictional reply. Review the new line and click **Process claim**. The checks run again and the case becomes **Ready**.
3. **Review the amount.** The policyholder pays the first ₹1,000 of the loss, called the deductible. The estimated settlement is therefore ₹22,000. Inspect the evidence and confirm the approval.
4. **Record the payment.** Post the simulated entry, then open **Outbox** to see the requests and payment confirmation. Check **Activity** to see the sequence of decisions.

**Explore a different outcome.** Select **New claim** and use the prefilled collision example. Process it, then submit the same invoice number in another new claim. The second case goes to the exception queue. The first submission stays available for review.

> Use fictional documents only. The browser keeps changes in this tab’s memory and reads files locally. Refresh or choose **Reset** to restore the six examples. No messages are delivered and no funds move. All rules are illustrative. This independent portfolio project has no insurer affiliation.

## The business problem

An invoice can look complete while still being a duplicate, falling outside the policy year or exceeding a reviewer's authority. Re-entering information across a claims inbox, policy records and a finance screen creates opportunities for errors. ClaimFlow automates repeatable checks and makes the reason for each exception visible.

Consider the [sample repair invoice](examples/repair.pdf). Asha Rao claims ₹18,500. The demonstration policy has a ₹150,000 limit and a ₹2,500 deductible.

| Stage | What the application does | What the reviewer sees |
| --- | --- | --- |
| Intake | Extracts the policy, date, invoice, amount and incident from labelled text or a text PDF | The extracted values and a Source tab with the original text |
| Policy check | Matches `MC-2041`, checks the date and limit, then subtracts ₹2,500 | A ₹16,000 estimate with the calculation inputs |
| Investigation | Checks for a repeated invoice, missing theft evidence and amounts above ₹50,000 | Either a clear route or a list of flags that block approval |
| Review | Records a reason for the decision and preserves earlier evidence after corrections | A timeline of the original submission, requests and revisions |
| Settlement | Accepts only the exact approved amount and prevents repeat entries | A single payment reference and a simulated customer update |

**Why distinguish Approved from Settled?** If the finance step fails after a decision, the approved case stays visible for a retry. A repeated payment request cannot create a second register entry for the same invoice.

## What runs online and what runs locally

The free [GitHub Pages version](https://souravjanbandhu.github.io/claimflow-automation/) uses the same dashboard as the Python application. During the build, the Python service creates the six fictional examples from a fresh database. The public site uses [browser code](pages/demo.js) for subsequent checks and state changes. Each visitor gets a separate session.

| Capability | Live browser demo | Full local application |
| --- | --- | --- |
| Intake and review | Interactive rules, PDF.js text extraction, editable evidence and decisions | FastAPI, Python document parsing and LangGraph |
| AI | **Run live AI** invokes Qwen2.5 0.5B through LangGraph and n8n | Optional live inference through Ollama |
| Records | In-memory queue, register and outbox reset on refresh | SQLite stores cases, revisions, submissions and register entries |
| Integrations | Private n8n webhook and live review routing | n8n webhook intake and Playwright browser automation |
| Monitoring | Explore counts and results in your own session | API metrics and persistent case history |

## How the AI agents work

The online model selects a bounded reviewer suggestion. The [saved trace](docs/sample-ai-trace.json) illustrates a separate desktop run. The full application uses one local Qwen3 4B model in three roles. LangGraph controls the order of work and restricts the actions available to each role.

- **Intake agent.** Reads the labelled lines independently of the parser. If it reports a different amount, the reviewer sees a disagreement flag. The model cannot overwrite the source amount.
- **Investigation agent.** Selects the first check and explains why. For a theft it may choose the police report check. The remaining controls run every time, regardless of the first choice.
- **Handoff agent.** Drafts a short internal note from the fields and flags. A generated note cannot approve a case or issue payment.

In the local application, if a model call times out or returns an invalid response, the application records the fallback, completes the rule checks and routes the case for review. The default rules-only mode also works without a model.

## How the local systems connect

```mermaid
flowchart LR
    A[Reviewer or n8n] --> B[FastAPI intake]
    B --> C[LangGraph checks]
    C --> D[(SQLite queue)]
    D --> E{Human review}
    E -->|Request evidence| B
    E -->|Approve| F[Finance screen or robot]
    F --> G[Simulated register]
    E -->|Decline| H[Local outbox]
    G --> H
```

| Implementation | What to look for |
| --- | --- |
| [Python and LangGraph](claims/flow.py) | Structured model responses, conditional routing and mandatory controls |
| [FastAPI](claims/api.py) and [SQLite](claims/store.py) | Repeatable requests, stale review protection, revisions and settlement transactions |
| [n8n workflow](integrations/n8n.json) | A manual trigger or webhook prepares a claim, retries failed requests and returns a queue receipt |
| [Playwright robot](robot.py) | A browser enters approved amounts in a separate simulated finance form and checks the receipt |
| [Staging checks](.github/workflows/verify.yml) and [demo deployment](.github/workflows/pages.yml) | Automated tests, temporary containers, browser checks and publication of the static demo |

## How to evaluate the project

The **Monitoring** tab separates cases that passed on their first submission from cases ready for review now. For example, four of the six original cases passed immediately. Only two are still ready because one was approved and another was settled. Use this distinction to identify rework without confusing it with queue size.

| Evidence | What it demonstrates |
| --- | --- |
| [20 automated tests](tests/test_cases.py) | Payment rules, stale decisions, duplicate handling, concurrent submissions, incomplete documents and model fallback |
| [100 synthetic requests](scripts/benchmark.py) | All 100 matched their expected rule routes across five repeated patterns. This is a regression check, not an AI accuracy score. |
| [Browser demo tests](pages/test_demo.py) | Guided review, PDF intake, duplicate detection, settlement, reset and visitor isolation on desktop and mobile layouts |

A real pilot would compare active review time, corrections and incorrectly cleared cases against manual review on unseen documents. The prototype makes no claims about production savings. It does not authenticate a police report, perform OCR on scans or connect to a real insurer. The Azure Logic Apps and Power Automate files are undeployed templates.

## Run the full application locally

For the Python service and persistent database, use Docker Compose.

```sh
git clone https://github.com/SouravJanbandhu/claimflow-automation.git
cd claimflow-automation
docker compose up --build
```

Open [127.0.0.1:8765](http://127.0.0.1:8765) and choose **Load demo cases**. Keep the local service on your own machine. It has no production sign-in or access controls.

On Windows with Python 3.14, double-click `Start ClaimFlow.cmd` for the native version. The setup guide covers a live local model, n8n and the browser robot.

[Illustrated reviewer walkthrough](docs/workflow.md) · [Setup and troubleshooting](docs/runbook.md) · [API examples](docs/api.md) · [Pilot plan and limitations](docs/delivery.md)
