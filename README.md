# Fieldwork

Read-only, evidence-driven open-source issue discovery. Build a reusable developer
profile, search public GitHub and review up to 10 investigated issues with task fit,
effort confidence, contribution requirements, claims/PR conflicts, community samples,
source links and actionable next steps. Missing evidence stays unknown. AI is optional.
Original code/assets are MIT licensed.

**Existing production deployments are reachable. This UI redesign requires manual
frontend and backend redeployment; none was triggered during this task.**
See [redesign verification](docs/ui-redesign-verification.md) for actual checks and
remaining real OAuth/inference verification. No autonomous coding, code execution/cloning, issue claims,
comments, forks, PRs, legal assent or runtime GitHub writes. No paid model/fallback.

## Run locally (Windows)

Python 3.12+ and Node 24. Preserve your existing .env:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python -m uvicorn oss_agent.api:create_app --factory --host 127.0.0.1 --port 8002 --no-access-log
```

Second terminal:

```powershell
cd apps/web
npm.cmd ci
$env:OSS_API_ORIGIN = 'http://127.0.0.1:8002'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run dev
```

Open http://127.0.0.1:3000. API docs: http://127.0.0.1:8002/docs.
Run one API worker per SQLite database. Do not expose local mode to a LAN/public host.

## macOS / Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
test -f .env || cp .env.example .env
.venv/bin/python -m uvicorn oss_agent.api:create_app --factory --host 127.0.0.1 --port 8002 --no-access-log
```

Second terminal:

```sh
cd apps/web
npm ci
OSS_API_ORIGIN=http://127.0.0.1:8002 NEXT_TELEMETRY_DISABLED=1 npm run dev
```

Windows was exercised locally; Linux/macOS commands and CI are documented separately.
For production mode locally: npm run build, then npm run start with the same API origin.

## Profile, discovery and safe keys

Explore/Profile accept languages/proficiency, skills/tools, interests, experience,
small task types, effort/time, scope/activity/license/CLA/DCO/AI-policy preferences.
No PDF, CV, name or email is needed. Explore shows real bounded results, blocked
observations separately, provisional fit coverage, effort assumptions and unknowns.
History and saved snapshots are persistent. Recheck saved issues explicitly before
calling them current. Open issue/repository links perform no GitHub write.

Zero keys permit anonymous public reads within shared quota. Supply only your own
least-privilege public-read PAT in masked Settings or backend .env; keys never belong
in NEXT_PUBLIC variables, browser storage or source. Local UI keys are memory-only.
Hosted UI keys use encrypted one-hour expiry. Test connection is metadata-only;
GitHub App absence does not block search. The existing owner's .env was not modified
or used for outbound tests in this implementation task. Replace keys personally
before explicitly running new live checks.

OpenRouter models are dynamically verified explicit-free, zero-priced and capable;
metadata/HTTP 200 is not inference readiness. Enable public-evidence consent only
when appropriate. Groq/Gemini remain metadata-only. No automatic inference at startup,
repair retry, paid fallback or purchases. Provider terms/quotas can change.

## Manual Model Lab (owner action after key rotation)

Settings separates visible MODEL_OK, assignment+approval structured case, and
unknown-policy/AI-mention case. Each button confirmation authorizes one synthetic
inference, bounded to 1600 output tokens, no retries. Select a freshly verified free
model after metadata testing; confirm account paid add-ons/top-ups are disabled.

CLI equivalent, from root (use your selected catalog ID, not the placeholder):

```powershell
.\.venv\Scripts\python manual_model_test.py --model "SELECTED-MODEL:free" --case visible --confirm-one-free-call
.\.venv\Scripts\python manual_model_test.py --model "SELECTED-MODEL:free" --case assigned_policy --confirm-one-free-call
.\.venv\Scripts\python manual_model_test.py --model "SELECTED-MODEL:free" --case unknown_policy --confirm-one-free-call
```

Run each only with separate intent; the script prompts secretly for a NEW key and
never reads root .env. Reports include PASS/FAIL reasons, model, finish reason,
visible/reasoning usage when reported, cost, latency, expected/validated JSON and
citation validity. Unknown cost is not zero. Visible-only success is insufficient.
Old readiness attempt ledgers remain local; do not rerun legacy smoke scripts as CI.

## Architecture and verification

FastAPI/Python modular monolith, original Next.js/strict TS/Tailwind UI, typed OpenAPI,
local SQLite worker/SSE, optional hosted PostgreSQL/request-driven advancement.
No local SQLite copy or owner quota is used in hosted mode. Missing hosted settings
fail closed. Hosted integration still requires the external checks listed in the
[deployment runbook](docs/vercel-deployment.md). Git auto-deployment is off.

- [Final verification and limitations](docs/final-verification.md)
- [Architecture / sequence and decisions](docs/adr/0004-hosted-read-only-fieldwork.md)
- [Scoring rubric / pending real benchmark](docs/scoring-and-evaluation.md)
- [Security](docs/security.md), [setup and commands](docs/frontend-setup.md)
- [Screenshots](docs/screenshots/README.md), [OpenAPI](docs/openapi.json)

Routine checks use synthetic fixtures/denied outbound transports, not personal keys:

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check .
.\.venv\Scripts\python -m ruff format --check .
.\.venv\Scripts\python -m mypy
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python -m scripts.evaluate
.\.venv\Scripts\python scripts/export_openapi.py
cd apps/web
npm.cmd run generate:api
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd audit --omit=dev
npx.cmd playwright install chromium
npm.cmd run test:e2e
```

Set PLAYWRIGHT_BROWSERS_PATH to repository-root .playwright before installation if
needed (Windows verified workspace location). Browser tests own isolated API 8001/web
3000 processes, blank real keys, sanitized fixtures and production Next build.
Real PostgreSQL is opt-in with FIELDWORK_TEST_DATABASE_URL to a disposable DB; CI has
an isolated PostgreSQL service job. No service/database/deployment was provisioned.
