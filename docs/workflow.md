# Follow a claim through ClaimFlow

[Overview](../README.md) · [Run locally](runbook.md) · [API](api.md) · [Evaluation](delivery.md)

## Start with the missing report

Open **Load demo cases** on a fresh database and select **Mira Das**. A theft claim for ₹23,000 has a valid policy and a ₹1,000 deductible. The estimate is ₹22,000, but an estimate alone does not authorise settlement. The reviewer needs a police report number.

![Theft claim with a missing police report, a blocked approval and actions to request or update evidence](exception.png)

1. Select **Request evidence**. Enter a reason such as `Please supply the police report number.` The case moves to **Waiting**. Open **Outbox** to see the saved draft. No email leaves the machine.
2. Return to **Claims** and choose the same case. Select **Update evidence**. Keep the existing text and append `Report: FIR-1234` on a separate line. This fictional number illustrates a format check only.
3. Select **Process claim**. With the default rules and unchanged sample data the case moves to **Ready**. **Source** retains the earlier document. **Activity** records the original submission, request and new review result.
4. Check the document yourself. Select **Approve claim**, enter a reason and confirm. The state becomes **Approved**. The register still has no payment for this case.
5. Select **Record demo payment** or run the [browser robot](runbook.md#integrations). Verify a single ₹22,000 entry in the finance register. The case is now **Settled**.

The distinction between approval and settlement matters. A browser or network failure after approval leaves a visible case that the robot can pick up later.

## Read the workflow trace

The **Workflow** tab explains the latest processing run. The screenshot shows the original theft case before the report was supplied.

![Workflow trace with the parser, policy lookup, police report check, mandatory controls and exception handoff](workflow.png)

| Stage | Inputs and output | Why it matters |
| --- | --- | --- |
| Document extraction | Parse each labelled line. In AI mode, independently extract five fields into a typed response. | A missing or repeated value cannot silently become a trusted input. |
| Policy lookup | Match the policy against six synthetic records and compare the loss date and amount with the contract rules. | The amount and deductible come from explicit data and arithmetic. |
| Investigation plan | Choose invoice history, a police report check or a specialist assessment as the first tool. | The model has a limited set of actions and cannot invoke the payment API. |
| Mandatory controls | Run the two remaining checks regardless of which one came first. | A model choosing the wrong first tool cannot skip the others. |
| Handoff | Produce an internal note and route any flagged case to **Exception**. | A generated note never changes the amount or grants approval. |

### Two processing modes

**Rules only** uses the labelled parser, fixed branching and a template note. This is the fastest way to learn the application. **Local AI** uses the same controls plus three calls to one model in different roles. The system does not train or fine-tune a model.

The [graph implementation](../claims/flow.py) uses three response schemas. `Intake` returns typed document fields. `Plan` returns one allowed tool and a reason. `Brief` returns a bounded text note. The client retries a connection failure once. A transport or schema failure records a fallback, skips later model calls and forces review. A valid response with the wrong amount also forces review. A model can add a specialist referral even when the amount alone would not require one.

### Decisions and state changes

```mermaid
stateDiagram-v2
    [*] --> Ready: All checks clear
    [*] --> Exception: One or more flags
    Ready --> Approved: Reviewer confirms
    Approved --> Settled: Register accepts exact amount
    Ready --> Waiting: Request evidence
    Exception --> Waiting: Request evidence
    Waiting --> Ready: New evidence clears checks
    Waiting --> Exception: Flags remain
    Exception --> Ready: Corrected document clears checks
    Ready --> Declined: Reviewer declines
    Exception --> Declined: Reviewer declines
    Settled --> [*]
    Declined --> [*]
```

An exception can also remain an exception after reprocessing. The demo has no specialist override. A genuine high-value claim would need a separate review process beyond this prototype.

## Inspect the business rules

| Policy | Fictional policyholder | Limit | Deductible |
| --- | --- | ---: | ---: |
| MC-2041 | Asha Rao | ₹150,000 | ₹2,500 |
| MC-2072 | Kabir Shah | ₹100,000 | ₹1,500 |
| MC-2035 | Mira Das | ₹75,000 | ₹1,000 |
| MC-2098 | Dev Iyer | ₹200,000 | ₹3,000 |
| MC-2064 | Neha Roy | ₹120,000 | ₹2,000 |
| MC-2050 | Arun Nair | ₹90,000 | ₹1,000 |

The policy year is 2026. Loss dates must be valid calendar dates in that year. An amount at or below the deductible or above the policy limit is flagged. Claims above ₹50,000 require a specialist even within the limit. The system checks active invoice numbers across policies and ignores declined cases. It does not verify authenticity, infer fault or predict fraud.

### Try three variations

Start with the [glass example](../examples/glass.txt). Change the invoice number for each independent scenario.

| Change | Expected result |
| --- | --- |
| Keep the original amount of ₹14,800 | Ready with an estimate of ₹13,300 |
| Change the amount to ₹50,001 | Specialist assessment required |
| Add a second `Amount:` line | Ambiguous amount and blocked approval |

## Read the dashboard

![Monitoring panel for six synthetic cases, showing first-pass outcomes, processing time and open exceptions](monitoring.png)

The sample queue has four cases that passed their first checks, but only two are still ready. The other two advanced to approval and settlement. This explains the difference between **first pass** and **ready now**.

- **First pass** reads the first event on each case. Later corrections do not rewrite the original outcome.
- **Processing time** measures the latest graph run for each case. It excludes upload parsing, queue time, the reviewer and settlement. The dashboard averages those latest runs.
- **AI requested** and **AI fallbacks** describe the latest run per case. An extraction disagreement raises an exception without counting as a service outage.
- **Settled amount** sums the net amounts of settled cases. It is simulated money, never a measure of savings.

## Trace the implementation

Start at [the browser](../claims/static/app.js) and follow a request through [the API](../claims/api.py), [the graph](../claims/flow.py) and [the store](../claims/store.py). The browser displays the current case and sends the last version it observed. The server owns the business rules. For executable examples of edge cases, read [the tests](../tests/test_cases.py).
