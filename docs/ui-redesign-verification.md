# Fieldwork UI redesign and functional verification

Date: 2026-12-30. This report supersedes historical deployment-status statements in
older milestone reports. The existing production apps are reachable. This revision
has not been deployed; the owner will redeploy both applications manually.

## Delivered behavior

- Five working primary routes: Explore, Saved, History, Profile and Settings. Compact
  original identity, current-route treatment, real API/connection status, verified
  username/avatar when available, keyboard skip link and responsive navigation.
- Neutral light/dark token system, restrained blue accents, thin borders, dense rows,
  consistent native controls, visible focus and original Lucide/Radix styling.
- Compact Find Issues form with collapsible profile and scope/activity/policy/read
  controls. Optional proficiency is explicit. Aliases normalize before submission;
  typing commas remains editable. Native required/min/max validation applies to Save.
- Saved profiles use the existing API and become the active profile across navigation.
  The next real run request carries that profile; history can explicitly load it.
- Actual durable stages, partial assessments, SSE/replay in local mode, hosted advance
  polling, pause/resume/cancel and reconnect. Technical event logs are collapsed.
- Result search, status/language/known-or-unknown difficulty filters and sorting. Real
  labels, timestamps, observed skill fit and evidence coverage accompany effort and
  confidence. Blocked observations stay below the review list. No quota-filling rows.
- Inspector overview, contribution policies, claims/draft PRs, community denominators
  and evidence coverage. Raw excerpts and fit factors collapse. Issue/repository/fork
  links open the GitHub interface only. Owned save/remove/recheck remain real API calls.
- Separate GitHub account and BYOK settings, verified-free catalog, per-search public
  consent and Model Lab. Three synthetic lab cases show actual validation, cost/token
  reporting and unknown fields honestly. Fresh UI key entry and explicit one-call
  intent are required. Failed metadata clears stale model selection.

## Architecture and backend changes

[ADR 0005](adr/0005-compact-workspace-and-verified-identity.md) explains decisions.
Existing Next/FastAPI/journal/SQLite/PostgreSQL/session/vault architecture is retained.
No migration, new service, paid dependency or GitHub write implementation was added.

| Backend file | Minimal change | Deployment |
| --- | --- | --- |
| api.py | Owner-scoped typed GET auth/github/status; clear identity when replacing/disconnecting a key; report encrypted-ttl storage accurately | API required |
| github_auth.py | Preserve public identity verified by GitHub /user with safe avatar and bounded expiry; clear on disconnect | API required |
| web_contracts.py | Additive GitHubIdentity response | API required |
| investigation.py | Backward-compatible labels default for Assessment | API required |
| workflow.py | Populate labels from fetched issue data only | API required |
| docs/openapi.json and generated client | Regenerated additive contract, 32 paths | web + API |

Client fixes establish a guest session before parallel queries, discard private cache
on 401, avoid mutation retries in a replacement session, and remove redundant hosted
status reads. Hosted polling uses advance responses plus one event-log request every
five seconds and respects Retry-After. Existing origin/bridge/owner/lease/quota checks
remain enforced. Hosted jobs advance while the page is open; no independent serverless
scheduler was introduced. Local mode keeps SSE.

## Skills and design sources actually used

Installed vercel:react-best-practices, vercel:verification, vercel:env-vars and
vercel:routing-middleware were read and applied. Relevant bundled Next.js route-handler
and cookies documentation was read as required by apps/web/AGENTS.md. No dedicated
frontend-design, anti-AI-slop, accessibility or browser-testing skill was installed;
none is claimed. Those requirements came from the user's specification and were
checked with native semantics, keyboard tests, Playwright, axe and screenshot review.
No GitHub CSS, logos, templates or proprietary assets were copied.

## Actual local automated verification

Windows, Python 3.14.7, Node 24, Next 16.5.3. No personal credentials were supplied to
automated tests. Tests use isolated temporary databases and synthetic HTTP transports.

| Command | Actual result |
| --- | --- |
| .venv/Scripts/python -m pytest -q | 108 passed, 1 skipped; one Starlette/httpx deprecation warning |
| .venv/Scripts/ruff check . | Passed |
| .venv/Scripts/ruff format --check . | 72 files formatted |
| .venv/Scripts/python -m mypy | Passed, 30 source files |
| .venv/Scripts/python -m pip check | No broken requirements |
| .venv/Scripts/python -m scripts.evaluate | 25/25 synthetic gate cases; 0 false clear among 10 known-blocked cases |
| scripts/export_openapi.py + npm run generate:api | Completed, 32 paths |
| npm run typecheck | Passed |
| npm run lint | Passed, zero warnings |
| npm test | 25 passed across 4 files |
| npm run build | Production build passed |
| npm run test:e2e | 19 passed, including 40-screen matrix scans |
| npm audit --omit=dev --audit-level=moderate | 0 vulnerabilities reported |

The skipped test requires FIELDWORK_TEST_DATABASE_URL for an isolated real PostgreSQL
integration database. Hosted API isolation/restart/leases/vault semantics were exercised
on isolated SQLite, not mislabeled as local Neon validation. Existing CI includes a
separate PostgreSQL 17 service test. Actual CI results are reported separately after push; a local skip is not a PostgreSQL pass.

Coverage includes the real local FastAPI worker, production Next server and BFF over
HTTP with mocked upstream GitHub/provider responses; evidence/conflicts/history/save
persistence; pause/resume/cancel/replay; unsafe origins and URLs; masked key storage;
three validated synthetic Model Lab outputs; verified identity privacy, avatar rejection,
expiry and key replacement; frontend denied callback, disconnect, expiry; hosted polling;
actual normalized profile in the next run; result filtering and fork destination.
Mock OAuth and model responses do not establish production login or real model readiness.

## Actual production checks (guest, read-only)

Fresh unauthenticated HTTP client, no existing owner keys or login cookies:

| Endpoint | Observed result |
| --- | --- |
| fieldwork-agent-api.vercel.app/health | HTTP 200, ready=true, mode=hosted |
| Direct backend /runs without bridge | HTTP 403 |
| fieldwork-agent-oss.vercel.app/ | HTTP 200 |
| Frontend /api/backend/health | HTTP 200, ready=true |
| Frontend /api/backend/runtime | HTTP 200, hosted advance; App configured; writes=false |
| Frontend /api/backend/providers/status | HTTP 200, all four disconnected in fresh guest session |
| Frontend /api/backend/runs | HTTP 200, empty guest history |

This verifies real frontend/backend guest communication and fail-closed direct access.
It does not prove authenticated discovery, a production Neon write, the new identity
endpoint before deployment, or free inference. No production investigation/model call,
GitHub App setting, deployment setting, billing or existing .env was changed.

## Publication security verification

The staged-source/history/build scan inspected 215 tracked/index files, 264 historical
blobs and 532 built assets: zero credential findings. The root .env preservation
comparison returned true, and Git check-ignore confirms .env remains excluded. No
secret values or baseline hashes were printed. The scan covers configured key/token/
secret values and common credential patterns; it is not a proof against all sensitive
content. The final timestamp-only evaluation JSON and this factual report update were
reviewed separately. Both unchanged Vercel files still disable Git deployments.

## Visual inspection

Actual Chromium screenshots were captured and opened for inspection, not inferred
from a successful build. The [matrix index](screenshots/redesign/README.md) links all
five major screens in light/dark at 1440, 1024, 390 and 360px (40 captures). Additional
inspector captures cover all four widths in both modes, with separate policy, evidence,
community, loading, empty, offline and Model Lab examples in screenshots/.

All matrix screens undergo axe WCAG A/AA scans and horizontal-overflow assertions.
Review caught and fixed an inline-link color-only distinction, unreliable skip focus,
result-group spacing and cramped profile selects at 390px. Profile fields now stack
at <=480px. Capture helper restores top scroll and clears focus after axe so sticky
headers do not appear midway through a full-page screenshot. Desktop inspector is
intentionally independently scrollable; tablet/mobile details use normal page scrolling.
Chromium/axe coverage is not a full manual screen-reader or Safari/Firefox audit.

## Remaining external verification and limitations

- Real GitHub App login must be initiated by the owner. No completed user login was
  observed. Callback stays https://fieldwork-agent-oss.vercel.app/api/auth/github/callback.
  After manual redeployment, Connect GitHub, approve read-only access and confirm the
  backend-verified username/avatar; then disconnect and confirm it clears.
- Real Model Lab needs a newly entered key and fresh explicit consent. No real inference
  was run during this redesign. Free metadata never proves output validity or account
  entitlement. Groq/Gemini remain restricted; no paid fallback or purchases exist.
- Browser fixture intentionally contains a competing draft PR and blocks its issue.
  Its result is not a real-world suitable contribution. Sorting/filtering regression
  cases cover multiple languages/gates and unknown values; live recommendation quality
  and difficulty calibration still require human-labeled public examples.
- Saved selection persists through navigation in memory; after reload select a saved
  profile explicitly. Guest history belongs to its session and is lost to the client
  if its cookie expires. Public identity metadata shares report-store retention;
  expired identity is hidden, not automatically purged from database backups.
- New backend contract and web must both be redeployed manually. No automatic Vercel
  deployment was performed. No new environment variables or migrations are needed.

## Local startup and manual journey

Preserve existing .env. From repository root:

```powershell
.\.venv\Scripts\python -m pip install -e ".[dev]"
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

Open http://127.0.0.1:3000. Save a profile with languages/skills and a narrow repository
scope. Use Explore to confirm it is loaded, then Find Issues. Review actual policy,
conflict and coverage evidence; zero matches remain zero. Save a report issue, revisit
Saved, recheck and compare History. Settings connects private keys; Test connection
is metadata only. Model Lab requires new key entry, a verified free structured model,
consent and separate intent for each case. Never infer availability from a review gate.

## Changed-file inventory

Source changes are in apps/web/src/app (tokens/layout/profile/settings/not-found),
components (shell/forms/results/inspector/progress/history/saved/connections/Model Lab,
new github-connection and page-heading), lib (API/generated contracts/types/profile/
results/live-run), and proxy.ts (allowlisted GitHub avatar images). Backend changes are
listed above. Regression changes are tests/test_hosted.py and apps/web/tests plus
e2e/workspace.spec.ts. scripts/scan_publication.py accepts an explicit preservation
baseline. README, architecture/design/security/roadmap, ADR 0005, this report and
synthetic screenshots document the revision. Git show --stat supplies the exact
commit file inventory. Existing dependency versions and deployment files are unchanged.
