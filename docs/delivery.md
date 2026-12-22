# Delivery and evaluation notes

## Scope

A motor insurance operations team wants to reduce repeated entry of invoice fields while keeping a human accountable for outcomes. The pilot covers labelled documents, fixed policy records, review, simulated settlement and local messages. Roles are demonstrated in one browser session. There is no identity provider, live insurer integration or external mail service.

| Workstream | Evidence in this project | Verification |
| --- | --- | --- |
| Multi-agent development | LangGraph, three schema-constrained Qwen roles and conditional tool routing | Local Ollama smoke test on the sample PDF |
| Workflow integration | n8n manual and webhook triggers, HTTP retry and queue response | Manual trigger executed in n8n 2.28.6 against the container API. Webhook path supplied for configuration |
| Business systems | FastAPI, SQLite, separate finance screen, Playwright RPA | Browser test posted two approved fixtures on its initial run and zero on replay |
| Monitoring and resilience | Exception dashboard, revision history, fallback trace, idempotent intake and register | Automated timeout, concurrency, stale review and duplicate tests |
| Testing and deployment | pytest, Ruff, Dockerfile, Compose and GitHub Actions | Python suite and local container runs completed. Hosted workflow awaits GitHub |
| Microsoft ecosystem | Logic Apps definition and Power Automate Swagger connector | Templates only. No tenant or gateway configured |

LangGraph is the chosen agent framework. AutoGen and CrewAI are alternatives. The executable workflow uses n8n plus Python. The system does not depend on subscriptions to Microsoft services.

## Acceptance criteria

- Each fictional policy is active in 2026 only. All amounts are whole INR. A claim must exceed the deductible and stay within the per-claim limit. The payment estimate subtracts the deductible. Dates are checked against the fictional policy period only.
- A missing or repeated field, invalid date, unmatched policy, missing theft report, active duplicate invoice, agent failure, conflicting extraction or value above ₹50,000 blocks approval. A high-value case stays with a specialist for external handling. This prototype has no specialist override.
- Ready means eligible for human review. Only clear cases can be approved. A human may decline with a reason or request evidence. Evidence updates retain earlier documents. Cases marked waiting must be reprocessed before a decision.
- HTTP 409 protects stale revisions and conflicting submission keys. Database transactions recheck invoice history before insertion. The finance register enforces unique invoices and exact approved amounts. Payment and simulated notification writes share a transaction.
- The API accepts up to 5,000 characters of text. File intake allows up to 1,000,000 bytes of UTF-8 TXT or up to three pages of text PDF. Use the labels in the examples and an invented unique invoice. Supported incidents are collision, glass, theft and flood. A report number only proves format, never authenticity.

## What was measured

The 20 pytest cases cover controls and lifecycle behaviour. A separate replay used 100 generated requests across five repeating scenarios. Two scenarios were ordinary glass claims. The other three were above the specialist threshold, missing theft evidence and unknown policy respectively. All 100 matched their expected rule routes. This is a regression benchmark with repeated patterns, not a model quality score, production throughput estimate or business savings figure.

The live model initially disagreed with the amount on a PDF containing a header and footer. The system sent it for review. Filtering AI input to original labelled lines resolved that sample. The saved [trace](sample-ai-trace.json) shows one successful run taking about 43 seconds on the local machine. Test unseen document formats and difficult cases before drawing broader conclusions. A field can be valid in form and still be wrong.

## Pilot plan

| Gate | Owner | Exit evidence |
| --- | --- | --- |
| Scope | Operations lead | Agreed fields, exception policy and manual baseline |
| Offline evaluation | Automation engineer and claims SME | Blinded field labels, false-clear rate, model disagreements and p95 latency |
| Shadow run | Review lead | Compare routing with human decisions without changing real records |
| Release review | Security, platform and operations | Access controls, rollback drill, monitoring, support rota and privacy approval |

Measure active reviewer minutes for matched claims with and without assistance. Estimate monthly capacity released as eligible volume × (baseline minutes − assisted minutes including rework) ÷ 60. Report waiting time separately. Deduct infrastructure and support costs before estimating financial benefit. Do not treat released time as cash savings.

## Operations and failure handling

On model outage the API retries connection failures once, then uses rules and marks the case for review. Select **Update evidence** to re-run after recovery. A data mismatch requires source verification. HTTP clients should retry with the original idempotency key. On a browser failure, reconcile the register by case number and rerun the robot. For a local rollback retain a copy of the SQLite database with the server stopped, then restore the previous compatible application version and snapshot in an isolated environment.

For Microsoft evaluation, provision a private authenticated gateway and enable access only to the intake operation. Replace the reserved hostname, validate the API key at that gateway and rewrite the upstream Host to the internal service name `claims`. The sample app itself does not enforce an API key. Supply the Logic Apps secure parameter from a protected secret store, restrict its trigger and protect run history. Alternatively import the Swagger definition as a Power Automate custom connector, configure the connection and map a synthetic form to SubmitClaim. Branch on status and display the receipt. Validate in a test tenant first.

Keep this lab off public networks. Production would require identity, role separation, authenticated service calls, rate and upload controls before parsing, isolated file scanning, encrypted storage, retention and redaction policy, independent audit storage, tested model evaluation and durable background workers. The synchronous API loads case history for comparisons. Replace that scan with indexed lookups and load test before scaling.
