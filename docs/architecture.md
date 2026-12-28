# Hercule architecture decisions

The [system diagram](../README.md#architecture) shows the boundaries. Each POST creates an investigation ID and a separate asynchronous task. Its graph owns the query, identifiers, hypotheses, tool history, evidence, remaining budget and report. Only the registry reads business records.

## Why LangGraph?

An investigation can take different paths after the same lookup. A payment record might expose a refund ID or contradict a pending order. LangGraph makes those branches explicit and testable. The [engine](../backend/app/agent/engine.py) defines six nodes. Initialization seeds the case. The investigator proposes a lookup or conclusion. Execution and collection return observations to the investigator. Verification can send the draft back. Reporting closes the case.

The provider receives a serialized context, tool schemas and previous observations. Gemini returns structured decisions validated by Pydantic. The registry validates each tool name and its individual argument schema. Record text is untrusted input. The registry exposes a fixed set of reads and accepts no shell command, SQL statement or arbitrary URL.

## Evidence and verification

A frozen evidence object preserves the source system, record ID, observation, record timestamp when available, collection time, tool and call ID. A stable evidence UUID lets repeated retrievals refer to one record. Two calls returning the same observation remain distinct in history.

For example, a captured charge on another order cannot substantiate a payment discrepancy. The engine checks that citations exist, that the requested order is cited and that the related records link to it. A proposed cause needs operational logs and corroborating business records. The engine also checks conflicts such as stock mismatches. The provider reviews the draft with the full evidence set and can request revisions. This review shares the original model's failure modes.

When verification fails, the investigator receives the gaps and can try another lookup. Without sufficient support, the report leaves the cause open. Repeated identical requests consume the tool budget and are rejected. Investigation and review share a model-call counter. An overall deadline and graph recursion cap bound execution. Timeouts and provider exceptions produce a failed case so that service errors remain distinguishable from insufficient evidence.

## Why persist state?

A browser refresh can interrupt a stream while the worker continues. [SQLite history](../backend/app/db/history.py) stores a complete snapshot per case at progress checkpoints. The API replays the saved event list using one-based positions. The final snapshot publishes the report and terminal events together. This design avoids a separate message broker and rewrites the snapshot as it grows.

Recovery is limited to reading the saved state. On startup the single worker marks unfinished jobs failed. Multiple workers would need coordinated job ownership and durable scheduling before they could safely share recovery duties.

## Replacing fixtures

Implement one read-only adapter per external system behind the [registry](../backend/app/tools/registry.py). Map external IDs, timestamps and versioned observations into the current evidence format. Use narrowly scoped service credentials, restrict access by case and redact sensitive fields before model submission. Distinguish a successful empty lookup from an unavailable service. Test both conditions and cross-system ID joins against recorded, sanitized responses before enabling a connector.
