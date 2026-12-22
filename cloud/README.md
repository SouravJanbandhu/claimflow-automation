# Live inference service

This directory contains the three cloud build contexts for a bounded synthetic demo. They are separate from the desktop database and from the free static review queue. A Pages build with no `pages/gateway.txt` preserves the recorded example. A build with a verified Railway HTTPS origin in that file enables **Run live AI**.

## What happens on a live click

1. The browser sends four scenario values to the gateway. The permitted inputs are a choice of four incidents, an integer rupee amount between 3,000 and 140,000 and two booleans for simulated evidence and duplicate history. The browser does not submit a document, an identity or a prompt.
2. The public [gateway](gateway.py) issues a short-lived, single-use ticket to a private [n8n workflow](automation/flow.json). n8n calls the gateway's evaluation route with its execution number. The gateway consumes the ticket before starting the model. An unknown ticket cannot run an agent.
3. The gateway generates a synthetic invoice and calls the same [Python LangGraph](../claims/flow.py) used by the local application. The private [model server](model/Dockerfile) runs Qwen2.5-0.5B-Instruct Q4_0 through llama.cpp. This is a smaller, CPU-friendly model than the optional desktop Qwen3 4B model. Each request performs fresh inference for field extraction, investigation tool selection and selection of a reviewer prompt from a bounded list. Currency and net amount are computed in Python.
4. The graph checks all controls, even if the selected tool is inappropriate. Model disagreement adds a flag. If a model call fails, the live endpoint returns an error instead of presenting a recorded result. The n8n workflow maps the result to the standard or specialist queue and includes its execution ID.
5. The browser displays the returned case with an execution trace. Further evidence edits use browser rules. Human decisions, simulated payments and notes remain in that browser tab.

## Deployment boundaries

Use a dedicated project with one instance of each service. Private service names must match the table.

| Service | Build source | Network |
| --- | --- | --- |
| model | `cloud/model` | Private, port 8080 |
| automation | `cloud/automation` | Private, port 5678. Do not add a public domain. |
| gateway | Run `python cloud/stage.py <empty-new-directory>` from the repository root, then use that generated directory | One public HTTPS domain to port 8000 |

The two private services must be reachable by Railway internal DNS. The gateway assumes one replica and one worker. It holds requests in memory, limits active inference to one and applies a per-process cap of 40 attempts per hour. These controls reset at restart. Origin checks restrict ordinary browser access but do not authenticate clients. Never send real claims. The demo has no admin console, shared record API or unrestricted model endpoint. The provider may retain routine infrastructure logs.

In a new deployment, verify `GET /health`, then test the full `POST /run` path from the intended site before enabling the Pages build. The health route alone does not establish successful inference. Private services may take time to start after inactivity and the free provider quota can run out. Remove the gateway configuration and rebuild Pages to revert to the static demo.

## Reproduce a smoke test

Use a synthetic collision at ₹18,500. Inspect the model name, n8n execution number, workflow trace, net estimate of ₹16,000 and independent amount check. Then enable the duplicate switch. A new run must flag invoice history. A theft without a police report must also route to a specialist. A small model can disagree with supplied fields. Always inspect the flags before drawing conclusions.

Run `python -m pytest tests/test_live_gateway.py -q` to check request validation, callback isolation, capacity handling and failure reporting without consuming hosted inference.

Model source: [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) and [the GGUF quantization](https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF). The build verifies the exact downloaded file against its SHA-256 digest.
