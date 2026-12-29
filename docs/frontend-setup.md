# Fieldwork 0.4 setup update

Exact local startup commands below remain valid. Current product scope and safe
Model Lab commands are in [README](../README.md); hosted setup is a separate explicit
future action in [vercel-deployment.md](vercel-deployment.md). Root .env is preserved;
GitHub App stays disabled/empty; this task uses no existing key for live calls.
The following Milestone 3 section is historical setup context, not the final scope.

# Milestone 3 local startup and verification

Verified environment: Windows PowerShell, Python 3.14.7, Node 24.18.0, npm 11.16.0.
Use Node 24 for the tested toolchain and Python 3.12+. Linux/macOS instructions are
provided but were not locally exercised. There is no deployment or paid API requirement.

## Windows: two terminals

From the repository root, prepare the backend without overwriting your existing .env:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Terminal 1, repository root:

```powershell
.\.venv\Scripts\python -m uvicorn oss_agent.api:create_app --factory --host 127.0.0.1 --port 8002 --no-access-log
```

Terminal 2, repository root:

```powershell
cd apps/web
npm.cmd ci
$env:OSS_API_ORIGIN = 'http://127.0.0.1:8002'
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd run dev
```

Open <http://127.0.0.1:3000>. API docs: <http://127.0.0.1:8002/docs>.
Port 8002 avoids an unrelated existing service on 8000 in the verified workspace.
The original `python -m oss_agent` still defaults to 8000; if that port is free,
use it and omit `OSS_API_ORIGIN` (the bridge defaults to 8000). Never stop an
unidentified server just to free a port. Run only one API worker per database.

PowerShell execution policy can block `npm.ps1`; `npm.cmd` works without changing
that policy. The web `.npmrc` places npm cache inside the workspace. Do not put
GitHub/model keys in the Next environment or use `NEXT_PUBLIC_` for any credential.
Use the backend root .env or the masked Connections form. Saved UI keys are memory
only. The backend must start from repository root to load that .env/data path.

## macOS/Linux equivalent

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

For a local production build, replace `npm run dev` with `npm run build` followed
by `npm run start`, keeping the same server-only API-origin environment variable.
Both servers bind to loopback. Public/LAN hosting is unsupported.

## Screens and behavior

- Discovery: configure a brief, investigate, inspect real partial/persisted results.
  Open advanced filters for skills, scope, dates, stars, effort and CLA/DCO constraints.
- Profile: edit and save reusable local filters. Profiles are append-only snapshots;
  the UI does not invent delete/update endpoints.
- History: reopen durable runs and compare two completed report snapshots.
- Saved: bookmark an owned completed assessment; remove it locally without claiming
  or changing a GitHub issue.
- Connections: connect/replace/test/disconnect installation-owned keys. Testing is
  metadata-only. Verified free structured models become selectable after OpenRouter
  metadata testing. Catalog connectivity does not prove successful inference.

No result is labeled verified available. Unknown difficulty stays unknown. Source
coverage and metric denominators remain visible. Opening a source is an explicit
external link; repository text is escaped and never executed.

The completed real readiness report can be opened locally with
`/?run=6663e77d-ccba-47c4-b15d-f1e2e0bffe67` if using this workspace's existing database.
Independent installations have their own history and start empty; no author data or
credentials are bundled into the client.

## Verification commands

Repository root:

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check apps/api tests scripts
.\.venv\Scripts\python -m ruff format --check apps/api tests scripts
.\.venv\Scripts\python -m mypy
.\.venv\Scripts\python -m pip check
.\.venv\Scripts\python scripts/export_openapi.py
```

Web directory:

```powershell
npm.cmd run generate:api
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
npm.cmd audit --omit=dev
```

Install browser binaries in the workspace (from repository root):

```powershell
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.playwright'
cd apps/web
npx.cmd playwright install chromium
npm.cmd run test:e2e
```

On Linux/macOS, export `PLAYWRIGHT_BROWSERS_PATH="$PWD/.playwright"` from root,
then run the equivalent npm/npx commands in apps/web. Linux may require Playwright's
documented browser system dependencies. Browser tests start their own isolated API
on 8001 and production web server on 3000; stop your development web server first.
They refuse occupied test ports and clean up only their own processes. Test GitHub
and model metadata are explicitly synthetic; inference is denied by the test transport.

`node scripts/visual-live.mjs` from apps/web is a separate read-only visual check
of the already persisted real report. It uses ports 8002/3000 and does not create a
job or perform another model smoke test. Do not rerun the live investigation or
structured-readiness scripts as routine CI; their attempt ledgers intentionally persist.
