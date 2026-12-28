# Hercule architecture

An order can be paid while fulfillment stalls. Hercule aims to trace such failures across disconnected records and explain which evidence supports each possible cause. The MVP targets a single investigation across simulated systems, with live progress and actionable findings.

Stage 1 provides a placeholder Next.js page, FastAPI GET /health, validated contracts and SQLAlchemy session setup. The diagram shows the intended investigation flow for later stages.

```mermaid
flowchart TD
    UI[Next.js] -->|POST query| API[FastAPI]
    API --> Graph[LangGraph state]
    Graph --> Provider[Provider interface]
    Provider --> Gemini
    Graph --> Registry[Validated tool registry]
    Registry --> Systems[Orders, payments, stock, shipping, support, logs]
    Systems -->|Observations| Graph
    Graph --> DB[(SQLite)]
    Graph -->|Events| API
    API -->|SSE and report retrieval| UI
```

## Planned execution

A service will create pending InvestigationState from the request and configured limits. Investigating nodes will establish an objective, propose competing explanations and select the next tool based on evidence gaps. Verification will seek contradictions and return to investigation when questions remain and budget permits. Sufficient evidence leads to completion. Insufficient evidence at the deadline or call limit leads to an inconclusive result. Unrecoverable errors lead to failure.

A backend provider interface will accept state and tool schemas and return validated decisions. Gemini will be the first adapter. The server will resolve allowed tool names and validate arguments against each input schema before execution. Fixture readers can later give way to business APIs behind the same contracts.

Store each tool call with its arguments, output or error. Link observations to calls by ID, source and timestamp. Link hypotheses and report findings to evidence IDs and verify references before publication. Persist state and events by investigation ID for replay and evaluation. Future integrations include warehouse services, ticketing platforms and event streams.

The browser will submit queries, subscribe to server-sent progress events and fetch reports by ID. Only the backend reads root environment settings. SQLite initialization currently creates an empty database with no investigation tables.
