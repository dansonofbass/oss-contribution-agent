# Open Source Contribution Agent

Local-first contribution investigation. **Milestones 1–3 implemented**: bounded public
repository/issue discovery, policy/conflict/community analysis, deterministic gates,
durable jobs/checkpoints/SSE, evidence reports and opt-in free-model interpretation.
An original Next.js investigation workspace is included. No autonomous coding,
publishing or mandatory AI service.
Original code is MIT licensed; no third-party implementation code or assets copied.

## Setup

For the complete web application, follow [Milestone 3 startup](docs/frontend-setup.md):
API on loopback 8002, web on 3000. This avoids an existing unrelated service on 8000
in the verified workspace. The original API-only setup below still uses default 8000.
See [Milestone 3 verification](docs/milestone-3-verification.md) and
[screenshots](docs/screenshots/README.md) for actual results and remaining limitations.

Install Python 3.12 or newer. From this directory on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python -m oss_agent
```

macOS/Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
test -f .env || cp .env.example .env
.venv/bin/python -m oss_agent
```

The server binds to `127.0.0.1:8000`; docs at <http://127.0.0.1:8000/docs>, schema at
`/openapi.json`, liveness at `/health`. Stop with Ctrl+C. Do not bind publicly.
No keys are needed for anonymous public search within GitHub quota. Optional keys
belong to each installation; leave example values blank and protect .env permissions.
No provider is automatically contacted at startup. Installation downloads Python
dependencies; tests require no API access. `requirements.lock` records the verified
environment (Python 3.14 on Windows); pyproject specifies portable supported ranges.

## Milestone 2 discovery

See [the complete discovery guide](docs/discovery-guide.md) for Windows/macOS/Linux
commands, run controls, SSE replay, profile filters, provider checks and optional AI.
Use `/runs` for the new investigation engine; `/discovery` below remains the legacy
Milestone 1 contract. Only one server process may use a database.

Run `python scripts/readiness.py` in the virtual environment for metadata-only checks.
An explicit `--smoke` authorizes at most one free-only 64-token OpenRouter smoke test;
its atomic attempt ledger prevents automatic repetition. See
[actual results and account prerequisites](docs/provider-readiness.md).

## Legacy Milestone 1 API example

Discovery makes a bounded, real public GitHub GET when you explicitly invoke it:

```sh
curl -X POST http://127.0.0.1:8000/discovery -H 'Content-Type: application/json' -H 'X-OSS-Agent: local' -d '{"request":"parser tests","language":"Python","max_difficulty":3}'
```

PowerShell equivalent:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/discovery -Method Post -Headers @{'X-OSS-Agent'='local'} -ContentType 'application/json' -Body '{"request":"parser tests","language":"Python","max_difficulty":3}'
```

Retrieve `/reports/{id}` after restart. All reports say search-only/incomplete;
assignment blocks a result, otherwise further review is required. No fit/rank or
community metrics are invented. Difficulty filters are accepted for future use but
not applied until difficulty estimation exists. User request terms are sanitized,
not interpreted by a model. Search returns at most 20 issues; primary-language
matching does not establish actual task fit.

`GET /providers/status` returns metadata only. PUT `/connections/{github|groq|gemini|openrouter}`
with JSON `{"credential":"..."}` configures/replaces a session key. POST the same path
plus `/test` explicitly requests a metadata endpoint; DELETE disconnects. All mutations
require `X-OSS-Agent: local`. Do not put secrets in URLs or shell history. Prefer .env
for local setup. Restart clears UI credentials but reloads environment credentials.
The legacy `/discovery` endpoint never invokes a model. Groq/Gemini inference is blocked because free
account eligibility cannot be established from model metadata. OpenRouter additionally
requires an explicit free ID and reported zero prices, consent, and a bounded budget.
Quota remains unknown unless reported. The Milestone 2 worker adds bounded GET retries,
durable quota pauses and capped AI usage. No paid fallback exists.

## Verification

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\python -m mypy
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m scripts.evaluate
```

On macOS/Linux substitute `.venv/bin/python`. Offline tests use explicitly synthetic
HTTP fixtures, never real keys or public mutations. See [verification](docs/verification.md)
for historical results, [Milestone 2 verification](docs/milestone-2-verification.md)
for current results, [architecture](docs/architecture.md), [design](docs/design.md),
[security](docs/security.md), [ADR](docs/adr/0001-local-foundation.md), and
[roadmap](docs/roadmap.md). The full product contract remains in
`OSS-Agent-Codex-Master-Prompt.md`; Milestones 4–6 are not implemented.
