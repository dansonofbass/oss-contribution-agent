# Fieldwork deployment runbook

**NOT DEPLOYED. GitHub App intentionally disabled. New owner keys and real
structured-output tests pending.** This runbook is preparation, not authorization
to create projects, provision a database, buy services or deploy. Automatic Git
deployments are disabled in both vercel.json files. A later explicit deployment
task must intentionally enable Git deployments or use an authorized manual deploy.

## Verified platform references, 29-30 December 2026

Consulted official [FastAPI](https://vercel.com/docs/frameworks/backend/fastapi),
[Python runtime](https://vercel.com/docs/functions/runtimes/python),
[function limits](https://vercel.com/docs/functions/limitations),
[monorepos](https://vercel.com/docs/monorepos),
[Marketplace storage](https://vercel.com/docs/marketplace-storage),
[environment variables](https://vercel.com/docs/environment-variables),
[domains](https://vercel.com/docs/domains/working-with-domains), and
[Git deployment configuration](https://vercel.com/docs/project-configuration/git-configuration).
The FastAPI adapter detects pyproject dependencies and supports an explicit
`tool.vercel.entrypoint`. This repository uses **root app.py / app:app** and an
installed setuptools package at `apps/api/src`. Do not select apps/api as root:
the package metadata, migrations and ASGI entrypoint are in repository root.

The documented Hobby function limit is currently 300 seconds/2 GB; this application
sets 60 seconds and targets 25-second advance work, leaving headroom. Those are
limits, not a performance/SLA claim. Hobby has usage allowances and
[personal/noncommercial restrictions](https://vercel.com/docs/plans/hobby).
Owner must verify account eligibility and current limits before enabling anything.
No automatic paid upgrade, service purchase or credit top-up is permitted.

[Neon plans](https://neon.com/docs/introduction/plans) currently describe Free at
$0 with per-project 100 CU-hours/month, 1 GB storage and 5 GB public transfer;
compute suspends on exhausted CU-hours. Marketplace offers may differ: **confirm
the actual offer, limits, organization and no paid upgrade in the owner dashboard**.
Do not assume the app or integration can prove account billing status. Never
provision a paid offer to work around a free limit.

## 1. Source and account checks

Verify the handoff SHA on main, CI results, MIT license and reviewed staged contents.
Use `dansonofbass/oss-contribution-agent`; do not change visibility. It was public
when rechecked; the owner explicitly authorized sanitized publication to that public
repository. Existing remote main matched the initial local commit. Runtime GitHub
writes remain off. No .env, local database, readiness ledger, private report or browser
auth state is a deployment input. The root .vercelignore excludes local artifacts.

## 2. Two projects, same repository

| Setting | fieldwork | fieldwork-api |
| --- | --- | --- |
| Root Directory | `apps/web` | repository root (`.`) |
| Framework | Next.js | FastAPI |
| Runtime | Node 24.x | Python 3.12 (`.python-version`) |
| Install | `npm ci` | requirements.txt installs constrained root package; pyproject includes apps/api/src |
| Build | `npm run build` | no application build step; supported FastAPI adapter |
| Output | Next.js automatic | ASGI `app:app`, explicit pyproject entrypoint |
| Production branch | main, after verification | main, after verification |

Use isolated preview DB/secrets and a fixed reviewed preview origin for trusted
branches. Never expose production secrets to fork previews. No wildcard origins.
No Vercel CLI linking, creation or deployment was performed in this task.

## 3. Database and distinct secrets (owner action later)

Select a dashboard-verified Free PostgreSQL offer, candidate Neon Marketplace.
Use a dedicated least-privilege runtime role with DML permissions and no schema/role
creation; migration role alone needs DDL. Pooled TLS connection goes in backend
DATABASE_URL; use a direct TLS URL only in the migration operator's environment.
No database URL exists in this source. The adapter opens/closes one pooled-provider
connection per short transaction, with 5-second statement/connect limits; no
transaction spans HTTP. A shared advisory lock conservatively serializes writes.

Generate secrets locally at that future step; do not save them in source. Examples
print newly generated values only to the owner's private terminal:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Run the first command separately for FIELDWORK_BRIDGE_SECRET and SESSION_SECRET.
The second produces CREDENTIAL_ENCRYPTION_KEY. Use distinct values, never fake
defaults. Add as sensitive server-side Vercel variables. All secrets and URLs are
blank in reviewed [backend](../config/hosted-api.env.example) and
[frontend](../config/hosted-web.env.example) templates.

Backend variables actually implemented:

- FIELDWORK_MODE=hosted; DATABASE_URL; APP_BASE_URL (exact frontend HTTPS origin).
- FIELDWORK_BRIDGE_SECRET; SESSION_SECRET (session-token HMAC); CREDENTIAL_ENCRYPTION_KEY
  (Fernet key, independent of session/bridge keys).
- GITHUB_APP_ENABLED=false; GITHUB_APP_CLIENT_ID=; GITHUB_APP_CLIENT_SECRET=.
- ALLOW_PAID_MODELS=false; ALLOW_ONLINE_PUBLIC_CODE=false; GITHUB_WRITE_ENABLED=false.

Frontend server-only variables: FIELDWORK_MODE=hosted, OSS_API_ORIGIN (exact API
HTTPS *.vercel.app origin), APP_BASE_URL (exact frontend HTTPS origin), and the same
FIELDWORK_BRIDGE_SECRET. No NEXT_PUBLIC credentials. No shared owner PAT/provider
key is required or loaded by hosted mode. Guests use bounded anonymous reads or
their own encrypted expiring key. Groq/Gemini inference is unavailable.

Apply migration separately, never on function startup:

```powershell
# DATABASE_URL set privately by the operator to the migration connection.
.\.venv\Scripts\python scripts/migrate_hosted.py
```

Migration 001 is transactional, advisory-locked and idempotent; runtime does not
create tables. Back up with provider snapshot/export or pg_dump using the direct
connection before future migrations. Test restore to an isolated DB. Roll back
application only to a schema-compatible version; restore backup rather than silently
dropping columns. No local SQLite data/credentials/history are copied to production.
At free DB quota failure, requests fail safely; never provision/upgrade automatically.

## 4. URL/bootstrap order, no invented hostname

Import/create projects only after the next explicit deployment instruction. Request
`fieldwork.vercel.app` **if available**. If occupied, stop domain selection and ask
the owner for another name. This is not a reservation or an actual production URL.
No domain purchase.

An initial backend deployment may have APP_BASE_URL blank: health returns HTTP 200
with configuration_required/ready=false and data/control routes HTTP 503. It never
falls back to local SQLite or owner keys. Once Vercel assigns the actual API URL,
set frontend OSS_API_ORIGIN. Once the actual frontend domain is assigned, put that
exact origin in APP_BASE_URL on BOTH projects and redeploy them. A temporary Vercel
URL can bootstrap; when choosing the final URL, update both origins and redeploy.
Do not use localhost, broaden CORS, bypass bridge checks or enter dummy secrets to
make a preview appear ready. The runtime accepts one configured frontend origin.

## 5. Deployment smoke checks (not run against Vercel yet)

- GET API /health: 200 with status=ok, ready=true only after required config and
  migration are available. configuration_required, database_unavailable or
  migration_required means stop and fix settings/DB; no secret details are returned.
- Direct API /runs without bridge: 403. Bridge without valid guest session: 401.
  Browser BFF creates a high-entropy session; cookie must be HttpOnly/Secure/Lax,
  path /, host-only and 24-hour expiry. No tokens in JSON/browser storage.
- All four navigation screens, history link, disabled GitHub App explanation,
  empty/loading/offline/quota/partial states and keyboard mobile operation.
- One bounded anonymous investigation on explicit owner action. Each advance
  performs one stage and at most three uncached GitHub reads; 25-second target,
  90-second expiring lease, stage CAS and fence, persistent events/cache/reservations.
  Closing the tab stops advance requests; in-flight work can finish. Reopen resumes.
  Local mode alone uses the worker/SSE; hosted uses polling/event-log.
- New invocation sees the same run/report/bookmark; a different session cannot
  read/control it. Unknown/approval issues are never called confirmed available.
- Owner-entered **new** BYOK only, after confirming account settings. Metadata test
  first, explicit consent and one Model Lab confirmation per synthetic inference.
  No paid fallback/retry. Basic MODEL_OK is not structured-analysis readiness.
- API budgets: HTTP global 300/min, client/session 60/min; run creation 5/hour/session
  and 50/day global; GitHub 1000/day global, 180/hour/session, anonymous 40/hour
  shared; LLM 40/day global, 6/hour/session plus existing per-minute token guard.
  Reservations are conservative and charged before outbound attempts, not refunded
  on uncertain sends. Shared anonymous GitHub quota can still be exhausted elsewhere.

HTTP 429 includes Retry-After for ingress limits. Upstream quota pauses expose
retry_at and preserve progress. 403 indicates origin/bridge/host; 401 means expired
session; 409 indicates invalid transition/consent or local/hosted execution mismatch.
503 is configuration/storage/provider unavailable; inspect only sanitized diagnostics.

## 6. GitHub App after the real URL exists

Do not register/install now. After actual deployment, the owner creates the App:
homepage = actual frontend URL; web callback =
`https://ACTUAL-FRONTEND/api/auth/github/callback`; no webhook; no installation or
private-repository permissions; no repository write permissions. Keep expiring user
tokens enabled. Public repository reads and verified /user identity are sufficient.
Set client ID/secret on backend ONLY, enable GITHUB_APP_ENABLED and redeploy.
The web flow uses state bound to session, one-time consumption, S256 PKCE, fixed
callback, server exchange, verified identity and guest-session rotation. Tokens
expire in the one-hour encrypted vault; reauthorization is used instead of keeping
long-lived refresh tokens. Disconnect deletes local tokens; revoke the grant through
GitHub Settings / Applications for provider-side revocation.

Optional local CLI Device Flow: enable it only for the constrained local client;
client ID required, no client secret. API POST /auth/github/device returns user code
and fixed verification URL; POST /auth/github/device/poll honors server interval,
slow_down +5 seconds, original expiration and denial. DELETE /auth/github/disconnect
cancels. All local mutations require X-OSS-Agent: local. Web UI uses the web flow;
device API is local-only. Registration guide:
[GitHub user authorization](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app),
[PKCE support](https://blog.github.com/changelog/2025-07-14-pkce-support-for-oauth-and-github-app-authentication/).

Manually verify login, read-only public search, expiry, logout and grant revocation
with the actual App after owner approval. Mock coverage is not a live auth claim.

## 7. PostgreSQL test and external prerequisites

Local Docker engine access was unavailable; real PostgreSQL integration is not
claimed locally. A CI service job runs tests/test_postgres_integration.py using a
disposable PostgreSQL 17 instance. For an owner-provided disposable local DB, set
FIELDWORK_TEST_DATABASE_URL privately and run that test. It creates a random schema,
applies migration twice, exercises journal/CAS/cache/usage and drops ONLY that schema.
Do not point it at production. Hosted simulation uses isolated SQLite to test multiple
API instances, leases, tenant isolation and encrypted credential lifecycle.

Required before public production use: actual DB migration/restore test, observed
PostgreSQL CI, actual Vercel build and cross-invocation smoke, account free-tier
confirmation, new keys, explicit real model tests and later GitHub App registration.
No production security certification or indefinitely-free hosting guarantee is made.


Implementation CI update: the first published source commit passed the real
PostgreSQL 17 migration/journal integration and both Linux Python versions, plus
frontend/Chromium. See final-verification.md for the observed run. Local Docker is
still unavailable; actual Vercel/provider/App smoke remains a separate owner step.
