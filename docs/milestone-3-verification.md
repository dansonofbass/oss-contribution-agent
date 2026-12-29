# Milestone 3 verification — 29 December 2026

Milestone 3 implements the local developer intelligence workspace. Milestones 4–6,
autonomous coding, GitHub publishing and paid inference remain unavailable.

## Actual readiness operations

One bounded public GitHub investigation used configured read-only credentials.
Profile: FinTech/payments/blockchain, Python/TypeScript/Node.js/React, target effort
≤3, active reputable repositories, CLA/DCO and conflict inspection.
Run `6663e77d-ccba-47c4-b15d-f1e2e0bffe67` completed with **56/160 reads**, two
assessments, **121 evidence records** and **18 durable SSE events**.
See [public investigation artifact](live-investigation-results.json).

Initially GitHub returned 422 for inaccessible/nonexistent `ethereum/web3.py` scope.
The adapter now records incomplete evidence and continues valid scopes. The SAME
checkpoint was resumed. Stripe Python #2039 and #2040 were discovered; both require
CLA approval, and neither has verified difficulty ≤3 or confirmed availability.
Related merged #1165 is keyword-only, not a confirmed competing fix. Enrichment,
policy, conflict and community stages executed; incomplete coverage remains visible.
No candidates were fabricated.

After separate explicit approval, exactly one new OpenRouter POST used
`liquid/lfm-3-1.7b:free`, verified through live zero-price/capability metadata.
Public issue/CLA evidence only; strict schema; 1,200 output-token limit; zero price
ceilings; no retries or fallback. HTTP **200**, prompt **276**, completion **1,200**,
total **1,476** tokens, reported cost **0**. Structured content was invalid/empty.
Citation accuracy is **not measurable** without valid output. No AI analysis was
accepted. The original smoke ledger remains unchanged and the separate M3 ledger
persists. See [structured test artifact](structured-readiness-results.json).

GitHub read connectivity and OpenRouter metadata/HTTP connectivity are proven;
useful structured inference remains unproven. Groq/Gemini metadata results remain
in [provider readiness](provider-readiness.md); they do not prove account free-tier
entitlement. Both providers' inference stays disabled. No paid operation occurred.

## Implementation and decisions

Next.js App Router, strict TypeScript, Tailwind, accessible Radix tabs, Lucide,
TanStack Query and light/dark modes implement Discovery, profiles/advanced filters,
progress controls, sortable issue/repository results, evidence/policy/community
inspection, history/comparison, saved issues and BYOK connections.

Existing FastAPI/domain/adapters/SQLite architecture is preserved. Additive typed
response models generate frontend types from OpenAPI; migration 3 adds owned
bookmarks. The server-only Next bridge allowlists actual API routes, validates
original Host/Origin and mutation headers, streams SSE and preserves local guards.
Masked credential inputs bypass mutation caches and browser storage. Settings
connection tests use metadata only. Backend zero-price verification is authoritative.
See [ADR 0003](adr/0003-investigation-workspace.md) and [security](security.md).

Durable SSE cursors and polling support reconnect. Replayed historical pauses no
longer close resumed/completed streams. Partial results, cancellation, pause,
explicit budget increase/resume and retry timing use existing endpoints. Unknown
facts remain unknown. Approval conditions and possible conflicts are distinct.
Repository content is escaped, never executed. The original Fieldwork design uses
paper/ink and forest accents, flat lists, precise typography and restrained borders.

Read/applied installed `vercel:react-best-practices`, `vercel:verification` and
`vercel:env-vars`, including relevant React boundary/storage/async rules. Read
computer-use instructions during tool discovery; actual automation used Playwright.
No dedicated frontend-design, anti-AI-slop, Next.js, accessibility or Playwright
skill was installed. The master prompt and [design contract](design.md) governed
these requirements. Official Next/Tailwind/Radix/OpenRouter docs were consulted.

## Actual checks

Test environment: Windows, Python 3.14.7, Node 24.18.0/npm 11.16.0.

| Check | Result |
| --- | --- |
| Backend pytest | **79 passed**, 81.73s; one Starlette/httpx deprecation warning |
| Ruff check / format | Passed; **38 files** already formatted |
| mypy | Passed; **24 source files** |
| Editable install 0.3.0 / pip check | Passed; no broken requirements; pip version-check warning |
| OpenAPI export | **19 paths**, version 0.3.0, no network/credentials |
| Frontend typecheck / ESLint | Passed |
| Vitest | **17 passed**, 3 files |
| Next production build | Passed; 8 static pages and dynamic API bridge |
| Playwright Chromium | **10 passed**, production web + isolated real FastAPI/SQLite |
| Runtime npm audit (`--omit=dev`) | **0 vulnerabilities** |
| Configured-secret exact-match scan | **366 source/doc/build files**, 4 configured keys checked, **0 matches** |
| Real report browser check | HTTP 200; 2 assessments, 121 evidence, 18 replayed events, **0 page errors** |

Browser tests use explicitly synthetic GitHub/model metadata, blank real keys and
an inference-denying transport. Coverage includes persistence, keyboard tabs/skip
navigation/focus return, profiles/comparison, BYOK clearing/cache/storage safety,
consent rollback, SSE replay, pause/resume/cancel/reconnect, loading/empty/offline,
validation and cross-origin rejection. Targeted axe WCAG A/AA checks passed without
violations. This is not full manual accessibility certification. Chromium only.

**34 PNGs** were captured: real public reports and light/dark fixtures at 1440,
1024, 390 and 360 pixels, plus supporting screens/states. Representative images at
all widths were visually inspected. See [inspection index](screenshots/README.md).
Corrections included text sizing, link distinction, mobile focus, skip-link display,
provider-loading capture timing and offline port assumptions. No page overflow in
tested viewports. Harmless Node NO_COLOR/FORCE_COLOR warnings remain. Windows browser
paths/process teardown were corrected; final suites exit cleanly. CI was configured
but not executed remotely. The previous M2 evaluation artifact is retained, not
presented as a fresh M3 evaluation.

## Changed files

No Git repository exists here, so a reliable Git diff is unavailable. Inventory:

- `apps/web/`: package/lock/configuration, original styles/icon, App Router routes,
  server bridge, components, generated/typed client, SSE hook, unit/browser tests,
  and persisted-report visual helper. Build/dependency/browser caches are ignored.
- Backend: `api.py`, `web_contracts.py`, `domain.py`, `workflow.py`, adapters
  `journal.py`, `storage.py`, `investigation_github.py`; package version 0.3.0.
- Tests: `test_milestone3.py` and existing schema-version expectations.
- Scripts: `live_investigation.py`, `resume_readiness.py`,
  `structured_readiness.py`, `export_openapi.py`, `browser_fixture_server.py`.
- Root: `.gitignore`, `pyproject.toml`, `README.md`, `.github/workflows/ci.yml`.
- Docs: ADR 0003, architecture/design/security/roadmap/setup/provider updates,
  OpenAPI, readiness/browser artifacts, this report and screenshots/index.

## Remaining limits and local use

Single-user loopback installation only; one worker per database. Runtime keys are
memory-only; disconnect cannot erase root .env credentials. Only theme preference
uses browser storage. The .env ignore rule is present; tracked status cannot be
proved without Git. Back up SQLite before migrations. Old reports may lack new
timestamp/language fields; missing values remain unknown. Profiles are append-only
snapshots because update/delete endpoints do not exist.

Free catalogs change and advertised capabilities do not guarantee valid output.
The approved structured attempt exhausted its bounded output budget without valid
analysis. AI stays optional and cannot override deterministic gates. Community
observations are bounded proxy samples. Missing evidence never confirms availability.
No Firefox/Safari/device-lab or manual screen-reader verification was performed.

Use [exact startup instructions](frontend-setup.md): API loopback 8002; web
`OSS_API_ORIGIN=http://127.0.0.1:8002`; `npm.cmd run dev` in apps/web; open
`http://127.0.0.1:3000`. Configure/test metadata in Connections, set a bounded
developer profile/scope, leave AI off for deterministic discovery, and Investigate.
Review evidence/coverage before acting. Existing real report is linked in setup.
The unidentified service on port 8000 was left untouched.
