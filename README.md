# Hercule

Hercule investigates operational incidents across six simulated business systems. It follows links between records, tests possible explanations and produces a report that lets a reviewer inspect the evidence behind each conclusion.

**Live Gemini investigation ? ORD-1001**

Gemini 3.1 Flash-Lite selected three tools and retrieved six simulated records in a live run through the API. The dispatch log showed an expired token blocked pickup booking. A second log recorded that retries were paused.

![Hercule workspace after the live Gemini run](docs/overview.png)

![Gemini report with the dispatch log expanded](docs/report.png)

## Why investigate across systems?

A customer has been charged, yet checkout still asks for payment. The ledger confirms the charge. The order shows an outstanding balance. In the ORD-1002 example, the checkout log explains the mismatch: signature validation rejected the payment callback. That finding gives support a reason to escalate the callback failure before asking the customer to pay again.

## How an investigation works

~~~mermaid
flowchart LR
    UI[Workspace] --> API[FastAPI]
    API --> Agent[LangGraph investigator]
    Agent <--> Model[Gemini]
    Agent --> Tools[Read-only tools]
    Tools --> Records[(Simulated systems)]
    Records --> Evidence[Evidence collection]
    Evidence --> Agent
    Agent --> Review[Verification]
    Review -->|Evidence gap| Agent
    Review -->|Supported or inconclusive| Report[Report]
    Evidence --> DB[(SQLite)]
    Report --> DB
    DB --> API
    API -->|Live events| UI
~~~

- **Follow the records.** Gemini chooses among seven tools at runtime. Python validates and executes requests against local fixtures for orders, payments, inventory, shipping, support and service logs. An order lookup can reveal which transaction or shipment to check next.
- **Check the explanation.** Hercule checks citation IDs, record relationships and conflicting observations. A second model pass reviews the draft. If evidence is missing, the graph can investigate further within time and call limits or leave the cause unresolved.
- **Inspect the findings.** FastAPI streams progress to a Next.js and TypeScript workspace. SQLite preserves tool history, evidence and reports so reviewers can reopen cases and inspect the original records.

[Live investigation activity](docs/sample.png) | [Report with expanded evidence](docs/report.png) | [Architecture decisions](docs/architecture.md)

## Evaluation and limits

The [evaluation harness](backend/evaluations/runner.py) compares Hercule with a single model response without tools. It measures cause matching, required record retrieval, citation validity, unsupported claims, handling of insufficient evidence, tool calls and elapsed time.

**44 backend tests passed.** Across five offline scenarios, a mock provider exercised the real graph and tools. All five retrieved the required records. Four causes matched the fixture checks. The fifth case remained inconclusive because the latest carrier scan was unavailable. The live delivery example above is a single run. A five-case Gemini benchmark remains outstanding.

Hercule is a single-process prototype with shared local history. The same model investigates and reviews each case, so a human reviewer still needs to assess whether the cited facts justify the conclusion. Future work includes scoped read-only integrations and a larger set of independently reviewed incidents.
