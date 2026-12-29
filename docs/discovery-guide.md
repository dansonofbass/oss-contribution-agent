# Discovery and intelligence setup

Install/start using the root README. Preserve your existing .env. Run only one local
server process, bound to 127.0.0.1. No credentials are required for anonymous public
GitHub reads, but anonymous search/enrichment quotas are restrictive.

## Start a bounded real investigation

PowerShell:

```powershell
$headers = @{'X-OSS-Agent'='local'}
$body = @{
  profile = @{
    request = 'documentation tests'
    repositories = @('pallets/flask')
    language = 'Python'
    skills = @('Python', 'documentation')
    max_difficulty = 3
    allow_cla = $false
  }
  candidate_limit = 1
  repository_limit = 1
  sample_size = 3
  request_budget = 100
  use_ai = $false
} | ConvertTo-Json -Depth 5
$run = Invoke-RestMethod http://127.0.0.1:8000/runs -Method Post -Headers $headers -ContentType 'application/json' -Body $body
$runId = $run.id
Invoke-RestMethod "http://127.0.0.1:8000/runs/$runId"
curl.exe -N "http://127.0.0.1:8000/runs/$runId/events"
Invoke-RestMethod "http://127.0.0.1:8000/runs/$runId/report"
```

macOS/Linux:

```sh
curl -X POST http://127.0.0.1:8000/runs \
  -H 'Content-Type: application/json' -H 'X-OSS-Agent: local' \
  -d '{"profile":{"request":"documentation tests","repositories":["pallets/flask"],"language":"Python","skills":["Python","documentation"]},"candidate_limit":1,"repository_limit":1,"sample_size":3,"request_budget":100,"use_ai":false}'
# Substitute the returned ID:
curl -N http://127.0.0.1:8000/runs/RUN_ID/events
curl http://127.0.0.1:8000/runs/RUN_ID/report
```

This example target is not a claim of issue availability; search may return zero.
Read `/runs/{id}` for actual stage, partial assessments, safe errors and usage;
`/runs` provides history, `/profiles` saves/loads profile filters,
`/issues/{issue_id}/evidence?run_id={id}` provides evidence. Report returns 409 until
complete. The final state is AWAIT_SELECTION; no coding follows.

POST `/runs/{id}/pause`, `/cancel` or `/resume` with the mutation header. Resume uses
the last durable checkpoint, including after process restart. A quota pause cannot
resume before `retry_at`. To increase a consumed GitHub request budget explicitly,
POST `/resume` with `{"request_budget":200}` (maximum 500); charged requests remain.
SSE supports `Last-Event-ID` or `?after=N`. Cancel cannot recall a transmitted request.

Advanced profiles support languages, skills, frameworks, interests/topics,
organizations, repositories, labels, licenses, `updated_since` (ISO date), star bounds,
fork/CLA/DCO/test constraints, experience and preferred countries. Countries are
advisory; repository language never establishes geography. Experience is recorded
as user context, not a calibrated difficulty predictor. Natural-language terms use a
bounded deterministic query plan. Difficulty above your threshold is flagged, not
silently excluded; unknown difficulty stays unknown.

Reports keep gates ahead of scores. BLOCKED wins over NEEDS_APPROVAL and review.
Even otherwise clean sampled issues retain unlinked-work uncertainty; no result is
certified available. Community metrics show denominators/windows. Difficulty uses
verified issue-mentioned tree paths, not source/test execution.

## Optional AI

Set your own keys in .env using exact names from `.env.example`. Never paste keys
into issue requests, URLs, shell arguments or reports. Run metadata checks:

```powershell
.\.venv\Scripts\python scripts/readiness.py
# Optional: authorize one free-only smoke request:
.\.venv\Scripts\python scripts/readiness.py --smoke
```

Use `.venv/bin/python` on macOS/Linux. Keep `data/readiness-smoke-attempted.json`;
it is created before the single inference request, including a failed attempt.

For discovery AI, set `ALLOW_ONLINE_PUBLIC_CODE=true` (restart) or explicitly PUT
`/settings/consent` with `{"allow_online_public_code":true}`. Also set per run:
`"use_ai":true,"public_data_consent":true`. Optional `model` must be currently cataloged,
zero-priced, free, and support structured output. No model ID is hardcoded. Missing
keys/consent, quota exhaustion or invalid output yields a deterministic report with
a caveat. Only selected public excerpts leave the host; provider retention/training
terms vary. Groq/Gemini stay metadata-only because account free eligibility is unknown.

Paid mode and GitHub writes remain disabled; setting either flag true rejects startup.
Connection PUT/Test/DELETE use session memory, never SQLite for secrets. Replacement
resets auth health; disconnect does not remove the environment variable, which reloads
after restart. API consent changes last for the process. Revocation blocks new sends
but cannot recall an in-flight call. Public report/cache data is local plaintext.
