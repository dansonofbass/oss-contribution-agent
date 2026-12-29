# Fieldwork 0.4 implementation handoff

**NOT DEPLOYED; GitHub App intentionally disabled; new owner keys and real
structured-output tests pending.** Implemented in the existing project on Windows,
29-30 December 2026. Original MIT architecture/assets retained; no greenfield rewrite.

## Scope completed

- Reusable normalized developer profile: skills/languages/proficiency, tooling,
  domains, experience/years, task/effort/time, scope/activity/license/CLA/DCO/AI choices.
  No PDF/CV or identity upload. Typed contracts, defaults and validation retained.
- Diverse bounded query planning, preliminary screening/rejection reasons, public
  repository/issue discovery, deduplication, pinned policy/source/test retrieval,
  owner community fallback, CLA/DCO/assignment/approval/AI rules, claims/releases,
  exact draft/open/merged versus keyword/closed related work and community samples.
- Separate provisional evidence-weighted fit/coverage, difficulty/confidence,
  eligibility and recommendation. Unknown is not mismatch/permission. Blocked results
  remain visible; no fabricated quota filling. Explicit saved-issue recheck creates
  a fresh bounded deterministic run, never relabels the old report as current.
- Existing OpenRouter adapter/free router strengthened: zero-priced capable catalog,
  no repair retry/fallback, strict schema/all required properties, minimized public
  evidence and validated citations, injection/contradiction rejection, typed advisory
  tasks and conservative reservations/cache. Groq/Gemini metadata-only.
- Model Lab UI and adapted manual_model_test.py: independent visible, known required
  assignment/approval, and unknown-policy cases. One explicit confirmation per call;
  1600 output tokens, finish/visible/reasoning usage/cost/latency/validation diagnostics.
  The script prompts for a NEW key and never loads the root .env.
- Four-item original UI, contextual history, compact inventory, direct GitHub links,
  task/fit/effort/evidence views, progress controls, saved snapshots and clear failure
  states. Public facts and uncertainty stay distinct. Script nonces remove production
  unsafe-inline/eval; theme and Next receive per-request nonce.
- Hosted preparation: PostgreSQL journal dialect/migration, expiring opaque guest
  sessions, verified BFF/owner boundaries, encrypted TTL credentials, ingress/global/
  session/run budgets, durable leases/idempotency/fences/CAS, cache/events and bounded
  advance. No endless serverless worker or SQLite-in-/tmp. Local worker/SSE preserved.
- GitHub App is blank/disabled and does not block builds/search. Mocked web flow has
  exact callback, S256 PKCE, session-bound one-use state, verified identity and session
  rotation; local-only device flow has interval/backoff/expiry/denial/cancel. Tokens
  expire and require reauthorization; grant revocation remains an owner GitHub action.
- Root ASGI app.py/pyproject Vercel entrypoint, Python version, constrained package
  inputs, separate empty hosted templates, exclusions, migration procedure and exact
  two-project [deployment runbook](vercel-deployment.md). Git autodeploy is disabled.

Architecture/dependency and sequence diagrams: [ADR 0004](adr/0004-hosted-read-only-fieldwork.md).
Rubric/evaluation rationale: [scoring-and-evaluation.md](scoring-and-evaluation.md).

## Actual verification results

Windows Python 3.14.7, Node 24.18.0/npm 11.16.0. Final results are collected below;
no local mock result is a Vercel/PostgreSQL/provider production claim.

| Category | Actual result |
| --- | --- |
| Full Python regression | **107 passed / 1 skipped**, 95.73s including final privacy regression |
| Added hosted/matching targeted tests | 28 hosted/matching cases included in the passing full suite |
| Ruff lint / format | Passed; 72 Python files formatted |
| mypy | Passed, 30 source files |
| pip check / constrained deployment package dry-run | Passed; package 0.4.0 resolves without dependency conflicts |
| Synthetic workflow evaluation | 25/25 hand-labeled gates match; 10 blocked cases; 0 false-clears |
| Frontend strict typecheck / lint | Passed |
| Vitest | 22 passed, 4 files |
| Next production build | Passed; dynamic pages for per-request nonce, two server API handlers, CSP proxy |
| Playwright Chromium | **12 passed** in the final production suite; targeted Model Lab artifact refresh also passed |
| Runtime npm audit | 0 vulnerabilities |
| OpenAPI/client | API 0.4.0, 31 paths; OpenAPI and generated client regeneration both unchanged=true |
| Initial source/history secret scan | 150 tracked files / 149 history blobs; 0 findings; .env unchanged=true |
| Initial publication staged scan | 169 tracked/index files, 149 history blobs, 537 built files: 0 findings; .env unchanged=true |

Backend coverage includes domain gates/matching, missing/contradictory policy,
assignment/claim/exact draft PRs, schema/citation/model failures, budgets, SQLite
migration/recovery, explicit recheck, ownership and encryption. Hosted simulation
creates consecutive NEW API instances sharing isolated SQLite; each advance performs
at most three mocked GETs, completes a durable report, replays events and saves it.
Two sessions cannot read/control one another's runs/profiles/bookmarks/evidence.
Forged sessions/direct backend requests fail; leases are concurrent/idempotent,
expired/fenced writers cannot commit/reserve; credentials expire/delete/rotate.
Synthetic Model Lab tests prove one POST only, no paid route, correct known/unknown
policy and invalid/empty rejection. PKCE/state replay and device backoff/denial/cancel
are mocked; no real App was registered/authenticated.

Frontend coverage includes BFF original Host/Origin, secret-header spoofing, masked
transient keys/cache/storage, secure cookie creation/expiration, configuration failure,
body limits, filtering/forms/consent, SSE replay/control/reconnect, persistence/history,
loading/offline/empty/blocked states, keyboard/focus, targeted axe A/AA, all four widths,
three separately confirmed mock Model Lab cases and distinct production script nonces.

Observed/fixed failures are not hidden: legacy assigned-case expectations now reflect
cheap screening (unknown difficulty, explicit blocked record); model malformed-case
test expects ONE call per new no-retry contract; quota responses now preserve HTTP
429/Retry-After rather than generic 503. Browser failures exposed a duplicate text
locator and warm-cache completion race; fixture cache isolation and waiting for the
actual newly created run removed timing assumptions. History now polls active runs.
One Starlette/httpx TestClient deprecation warning and Node color-environment warnings
remain. pip's version-check warning did not affect dependency resolution.

## Visual and skill review

27 sanitized fixture screenshots are publication artifacts; eight old real-report
screenshots remain only locally. Representative 1440/1024/390/360 desktop/mobile and
light/dark screens were inspected. Corrections: readable fit annotations, separation
of excluded gate, obsolete duplicate score removal, mobile wrapping, explicit unknown
proficiency, useful offline origin instructions. No page horizontal overflow or axe
violations in tested views. Desktop inspector intentionally scrolls internally.
Chromium only; no physical device/manual screen-reader/Safari/Firefox certification.
See [screenshot index](screenshots/README.md).

Read and applied installed vercel:react-best-practices, verification, env-vars and
routing-middleware. Read bundled Next route/cookies/proxy/CSP docs and current official
Vercel/GitHub/Neon docs referenced in the runbook. No dedicated frontend-design,
anti-AI-slop, Next.js, accessibility or Playwright skill was installed. Product design
criteria, React review, targeted axe and actual screenshots were used, not invented
skills or a copied proprietary interface. No paid service or generator was used.

## Changed-file inventory

Backend: api/config/domain/investigation/workflow/intelligence/queries/routing,
journal/GitHub adapters; new postgres adapter, hosted session/vault/lease module,
GitHub authorization, matching, Model Lab and typed advisory tasks.
Frontend: bridge policy/route and GitHub callback, nonce proxy/layout/providers,
profile/tag inputs, compact shell/workspace/results/inspector/history/saved/settings,
Model Lab, typed/generated client, live polling/SSE, tests and build configuration.
Root: app.py, pyproject/version 0.4.0, locks/requirements, Python/Vercel/ignore config,
blank environment templates, manual script, migration and offline CI service job.
Tests/scripts: hosted/matching/opt-in PostgreSQL, BFF/browser additions, safe scan,
export/fixtures; legacy assertions updated only for explicit new contracts.
Docs: ADR, architecture/security/design/roadmap, README, rubric, deployment guide,
verification and sanitized screenshots. Runtime data/readiness artifacts are excluded
from the published current tree while local files/ledgers are preserved.

## Real versus mock, limits and next steps

No new live GitHub investigation, provider metadata validation or model inference
used existing keys. Previous visible MODEL_OK was owner-reported, not independently
rerun here and not structured readiness. .env remained byte-for-byte unchanged;
no values/fragments were output. Prior attempt ledgers were not removed or bypassed.

Real PostgreSQL integration is skipped locally: Docker engine access was unavailable,
and no disposable FIELDWORK_TEST_DATABASE_URL was supplied. Separate reproducible
PostgreSQL 17 CI/test procedure is included; CI results must be observed, not assumed.
Actual Vercel builds, cross-instance persistence/cookies, account free-tier eligibility,
live GitHub App and new-key structured analysis remain external verification steps.
No infrastructure, domain, DB, App or billing change was made. No production security
certification or indefinitely-free hosting guarantee.

Guest session access expires after 24 hours; losing it cannot recover anonymous
bookmarks. Hosted credentials expire after one hour, cleanup is request-driven, and
run/profile retention needs an operator policy. Backups can retain ciphertext.
The conservative journal-wide advisory lock bounds concurrency and is not a large
scale design. Difficulty/time estimates are heuristic; time budgets are advisory.
Community is a bounded proxy sample. Saved profiles remain append-only. Missing
evidence, inaccessible scope and unknown model cost never mean permission/free usage.
20-30 human-audited real issue evaluation remains explicitly pending owner consent.

Repository main and connected account were rechecked. Existing remote main matched
initial local commit 4709610122795fec58b26b8cd7bc6b9520904ce6. Repository was PUBLIC;
owner explicitly approved sanitized publication there. Visibility is unchanged.
Existing legitimate Git author configuration is used. Exact final local/remote SHA
and observed CI outcome are reported in the handoff after commit/push verification.

Owner next step: return with this report for explicitly authorized creation of the
two Vercel projects/free DB, actual origin/secrets/migration setup, then real URL and
GitHub App registration. See [exact startup](frontend-setup.md) and
[deployment variables/order](vercel-deployment.md). That step is not started here.


## Observed remote CI and final privacy fix

The initial published implementation commit e65117321d8c28f2424680cd24a12507ff301212
passed all four GitHub Actions jobs: Python 3.12, Python 3.14, real PostgreSQL 17
integration, and Linux frontend/production Chromium including contract consistency.
[Observed run](https://github.com/dansonofbass/oss-contribution-agent/actions/runs/52607477741).
This is real CI execution, not a local PostgreSQL claim or a Vercel deployment.

A final security review removed free-form profile skill/framework strings from
optional model context. Only selected public evidence, public gate IDs and numeric
observed fit coverage are sent. A regression fixture asserts private profile notes
never enter model context; no live provider call is made. The PostgreSQL integration
fixture also now covers real session resolution, encrypted vault, fenced lease/
checkpoint and reopened-adapter tenant isolation. Its final CI outcome and exact
security-fix commit SHA are reported in the final handoff after publication.
