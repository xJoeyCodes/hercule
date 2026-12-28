# Hercule local API and evaluation

Run from backend in PowerShell using Python 3.13. Configure GEMINI_API_KEY and GEMINI_MODEL
in the repository root .env. The default database is hercule.db relative to the working directory.
Use a separate DATABASE_URL for experiments. Startup creates the SQLite tables.

```powershell
.venv/Scripts/python -m pip install -r requirements.lock
.venv/Scripts/python -m app.main
```

The API listens on http://127.0.0.1:8000 by default. Open /docs for interactive requests.
FRONTEND_URL specifies one allowed browser origin (default http://localhost:3000).
This local prototype shares history with all clients that can access the server. Keep it on loopback.

## Start and recover an investigation

```powershell
$api = "http://127.0.0.1:8000/api"
$scenario = (Invoke-RestMethod "$api/scenarios")[0]
$body = @{query=$scenario.query} | ConvertTo-Json
$job = Invoke-RestMethod "$api/investigations" -Method Post -ContentType application/json -Body $body
$url = "$api/investigations/$($job.investigation_id)"
curl.exe -N "$url/events"
Invoke-RestMethod $url
Invoke-RestMethod "$url/evidence"
Invoke-RestMethod "$api/investigations?limit=25&offset=0"
```

- GET /api/scenarios lists five public IDs and queries. Evaluation labels stay in backend/evaluations.
- POST /api/investigations accepts only query (1-2000 trimmed characters). HTTP 202 returns
  investigation_id and pending status. Execution proceeds independently of the browser.
- GET /api/investigations lists metadata newest first. Limit is 1-100. Offset starts at zero.
- GET /api/investigations/{id} returns the current snapshot, including tool history,
  hypotheses, events, evidence, metrics, finished_at and final_report. Tool calls count attempts,
  including rejected requests. Model calls include verification attempts. Elapsed seconds measure
  the execution budget consumed at the latest checkpoint.
- GET /api/investigations/{id}/evidence returns the evidence list. Parse observation as JSON
  to inspect the original record. Evidence UUIDs are distinct from event positions.
- GET /api/investigations/{id}/events streams SSE messages with a one-based id and JSON data
  containing kind, investigation_id, status, timestamp and message. Save the last processed ID
  per investigation. Supply ?after=2 to start at event 3 or use Last-Event-ID, which takes
  precedence. On refresh, fetch detail and resume after events.length. Close EventSource when
  report_completed arrives. On connection errors recheck finished_at and close if set.
  Invalid cursors ahead of history return 400. Unknown investigations return 404.
  Malformed IDs and invalid request fields return 422.

The engine writes each progress checkpoint as a single SQLite snapshot, then atomically
publishes terminal events with the report. The stream polls that snapshot every 250 ms.
Run one application process per database. Independent asynchronous tasks own their graph
state. Startup marks interrupted jobs failed, retaining their last saved evidence and events.
Execution cannot resume after a process restart. Start a new case to retry.
A timeout, rate limit or provider error produces a failed status with a sanitized message.
Check the error event before retrying. No automatic model fallback is enabled.

## Evaluation

Run from backend. The first command exercises deterministic contracts and mocked orchestration
without Gemini. The second runs just the mocked paired evaluation and prints measured call
counts and elapsed times. The last two commands send billable requests to Gemini.

```powershell
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m pytest tests/test_evaluation.py -s
.venv/Scripts/python -m evaluations.runner --live --order ORD-1001
.venv/Scripts/python -m evaluations.runner --live
```

The live runner emits one JSON line per pair. Both arms receive the same public question and
model. Hercule can retrieve records and revise its answer. The baseline receives one call with
no tools or records. This compares access to the complete investigation system against
query-only answering. The baseline has no opportunity to retrieve or cite evidence.
Only the scorer sees reference labels. Each arm has its own elapsed timer in seconds.
A failed arm produces a failed outcome, null correctness scores and a nonzero runner exit.

- cause_match checks the completed root claim against fixture-specific groups of English
  keywords. Missing a required concept fails the match. It can miss paraphrases or negation.
- required_retrieval is the fraction of reference event IDs retrieved. missing_records lists omissions.
- citations_valid checks root citation UUID membership in retrieved evidence. A claim without
  references fails. No claim and no references gives null.
- unsupported_root_claim flags assertions in ambiguous cases, unknown or absent citations,
  a missing decisive event citation or a concept mismatch. This heuristic covers the root claim.
  Read the claim and underlying records to assess meaning and any other statements manually.
- insufficient_handled checks for an inconclusive outcome with no cause on the ambiguous case.
  Null means unavailable or inapplicable. Compare outcomes and failures alongside tool_calls and seconds.

Mock provider tests exercise the real graph and fixture tools. Their outcomes measure
orchestration behavior only. Live results depend on model, credentials and service availability.

## Browser demonstration

In another PowerShell terminal from the checkout root:
    
    cd frontend
    npm.cmd ci
    npm.cmd run typecheck
    npm.cmd run build
    npm.cmd start

Open http://localhost:3000. Select New investigation and choose an example.
The browser uses http://127.0.0.1:8000/api by default. If needed set
NEXT_PUBLIC_API_URL to the public backend URL including /api before building.
Keep Gemini settings only in the backend root configuration described above.
Use the report link to inspect citations. History restores completed and
inconclusive reports. Without Gemini configuration, the case records a failure.
Avoid simultaneous Next builds against the same checkout.

### Refresh the sample investigations

The Scenarios and Evaluations views include saved offline runs. They use the test
provider and the normal engine. Refresh them from backend with
`.venv/Scripts/python -m evaluations.export_demo` and rebuild the frontend.
Only use the simulated fixtures for this export. Inspect frontend/app/samples.json
before committing because it contains the retrieved source observations.
