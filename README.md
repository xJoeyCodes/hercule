# Hercule

Hercule investigates order, payment, stock and delivery incidents across six simulated business systems. Give it an order ID and a question. It returns a report with links to the records behind its conclusion, or explains what remains unknown.

**The business data is simulated.** With Gemini configured, the model chooses read-only tools at runtime. Python executes those calls against local JSON records and sends the results back for the next decision. Automated tests use a separate mock provider. The application has no scripted fallback when Gemini fails.

[Architecture](docs/architecture.md) ? [API and evaluation guide](docs/stage-4.md) ? [Investigation graph](backend/app/agent/engine.py) ? [Tests](backend/tests)

![Hercule overview](docs/overview.png)

[Open the full ORD-1001 report screenshot with expanded evidence](docs/report.png). The overview shows the local workspace. The report uses an isolated mock run. [Explore a saved sample](docs/sample.png) through Scenarios or Evaluations to inspect the tool calls without model credentials.

## Why investigate across systems?

A customer has been charged, but checkout still asks for payment. The payment ledger can confirm capture. The order record can show an outstanding balance. Neither explains the mismatch alone. In the ORD-1002 simulation, the checkout log reveals that signature validation rejected the callback. That distinction matters before asking the customer to pay again.

## What you can do

- Start with a natural-language question or choose one of five example orders.
- Follow tool requests, returned records and hypothesis changes as events arrive. Reconnect to replay missed events.
- Inspect the cited records behind a proposed cause, review rejected explanations, and see open questions and recommended actions.
- Reopen saved investigations and compare live evaluation results against a single-call baseline.

## Architecture

~~~mermaid
flowchart TD
    UI[Next.js workspace] -->|POST query| API[FastAPI]
    API --> Init[Initialize investigation]
    Init --> Agent[LangGraph investigator]
    Agent <-->|Structured decisions| Model[Gemini]
    Agent -->|Lookup| Tools[Validated tool registry]
    Tools --> Data[(Simulated business records)]
    Data --> Evidence[Collect and deduplicate evidence]
    Evidence --> Agent
    Agent -->|Proposed conclusion| Verify[Check citations and record links]
    Verify -->|Evidence gap within budget| Agent
    Verify -->|Approved| Report[Investigation report]
    Agent -->|Insufficient evidence or budget exhausted| Report
    Evidence --> DB[(SQLite checkpoints)]
    Report --> DB
    DB -->|History and event replay| API
    API -->|SSE and JSON| UI
~~~

The investigator chooses one tool at a time. An order lookup can reveal a payment ID, shipment ID or SKU. Those links make new searches possible. Every retrieved record has a stable evidence UUID and a separate tool-call UUID. The engine validates proposed citations against the current investigation and checks whether records belong together. A second pass using the same model reviews the explanation. If the checks expose a gap, the graph can request more evidence.

### Simulated systems

The [record fixture](backend/fixtures/records.json) contains timestamped snapshots and events linked by business identifiers. The [registry](backend/app/tools/registry.py) exposes seven typed lookups.

| System | Tool | What it can establish |
|---|---|---|
| Orders | `get_order` | Order status and links to related records |
| Payments | `get_payment`, `get_refund` | Charge and refund states |
| Inventory | `get_inventory` | Warehouse and storefront quantities |
| Shipping | `get_shipment` | Latest recorded carrier state |
| Support | `get_support_tickets` | Customer reports and ticket status |
| Logs | `search_system_logs` | Service events filtered by order, service or message |

The fixtures include distracting records and incomplete histories. A missing scan alone cannot establish where a parcel was lost. Expected answers live separately under `backend/evaluations/`. The registry reads only the business fixture.

## Run locally

Use **Python 3.13**, **Node.js 22.17** and npm. Commands below use PowerShell from the repository root. Copy the template once on a fresh checkout.

~~~powershell
Copy-Item .env.example .env
~~~

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in the root `.env` for investigations. Use a model ID that supports structured JSON output, without the `models/` prefix. The UI, history and offline tests work without credentials. Starting an unconfigured model run records a failure.

**Terminal 1 ? backend**

~~~powershell
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m app.main
~~~

Startup creates the SQLite tables. Check [health](http://127.0.0.1:8000/health) or open [interactive API docs](http://127.0.0.1:8000/docs).

**Terminal 2 ? frontend**

~~~powershell
cd frontend
npm.cmd ci
npm.cmd run dev
~~~

Open [Hercule](http://localhost:3000), choose **New investigation**, select an example and start. In the report, expand a cited record to inspect the source observation.

### Configuration

Process variables override the root [environment template](.env.example) values copied to `.env`. Keep credentials in the backend environment. Only the public API URL belongs in the browser.

| Variable | Default or purpose |
|---|---|
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Unset by default. Required for live requests. |
| `DATABASE_URL` | `sqlite:///./hercule.db`, relative to the backend working directory |
| `BACKEND_HOST`, `BACKEND_PORT` | `127.0.0.1`, `8000` |
| `FRONTEND_URL` | Allowed browser origin, `http://localhost:3000` |
| `MAX_TOOL_CALLS`, `MAX_MODEL_CALLS`, `MAX_SECONDS` | Per investigation: 12 tool attempts, 16 model calls, 120 seconds |
| `NEXT_PUBLIC_API_URL` | Optional frontend override, default `http://127.0.0.1:8000/api`. Set before starting or building Next.js. |

## Evaluation and examples

The paired [runner](backend/evaluations/runner.py) sends the same question to Hercule and a single Gemini call without tools. This measures the combined effect of record access and iterative investigation. The scorer compares root-cause concepts with reference labels, checks required record retrieval and citation membership, flags potentially unsupported root claims, and checks abstention on the ambiguous case. It also records tool attempts and elapsed time. Keyword matching can miss paraphrases or negation. Citation membership alone cannot establish causality.

### Measured offline results

A local run of the full backend suite passed **44 tests**. The five cases below used a deterministic mock model with the real graph, registry and fixtures. Times measure one local run, including orchestration and tool execution. Live Gemini quality, latency and baseline differences remain unmeasured.

| Example question | Observed mock investigation result | Tool calls | Seconds |
|---|---|---:|---:|
| Why has delivery stalled for ORD-1001? | Pickup booking rejected after token expiry | 4 | 0.230 |
| Why does checkout still request payment for ORD-1002? | Invalid payment callback signature | 3 | 0.107 |
| Why is stock unavailable for ORD-1003? | Stock update dropped after retries | 4 | 0.150 |
| Why is the refund outstanding for ORD-1004? | Refund request missing currency | 4 | 0.149 |
| Where is ORD-1005 after handover? | Inconclusive because the latest scan was unavailable | 4 | 0.087 |

The mock retrieved all required events for each case. The four proposed causes passed the fixture checks. ORD-1005 produced no root claim. These are regression checks on a small known dataset.

~~~powershell
# From backend
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m pytest tests/test_evaluation.py -q -s
# Optional live comparison, incurs provider usage
.venv/Scripts/python -m evaluations.runner --live

# From frontend in a separate terminal
npm.cmd run typecheck
npm.cmd run build
npm.cmd start
~~~

Live pairs are saved locally in ignored `backend/evaluations/live.jsonl`. The Evaluations page reads this file. The [API guide](docs/stage-4.md) explains replay cursors and evaluation fields.

## Stack and repository map

| Path | Responsibility |
|---|---|
| `backend/app/agent/` | Python, LangGraph workflow and CLI |
| `backend/app/providers/`, `tools/`, `schemas/` | Gemini REST via HTTPX, read-only adapters and Pydantic contracts |
| `backend/app/api/`, `db/` | FastAPI, Uvicorn, server-sent events, SQLAlchemy and SQLite |
| `backend/fixtures/`, `evaluations/`, `tests/` | Business records, reference labels, evaluation runner and pytest suite |
| `frontend/app/` | Next.js App Router, React, TypeScript and Tailwind CSS |
| `docs/` | Architecture, API and verification notes |

## Limitations and next steps

Hercule is a local, single-process prototype. Clients share history. A restart preserves saved records and marks interrupted jobs failed. The fixtures are static, and the same model investigates and reviews the case. A convincing explanation can still be wrong.

The next engineering priorities are read-only integrations with scoped credentials, durable job resumption, access controls and a larger set of independently reviewed cases. A matched-context baseline would help isolate the effect of iterative reasoning from the benefit of accessing more records.
