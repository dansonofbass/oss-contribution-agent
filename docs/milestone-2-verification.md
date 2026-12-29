# Milestone 2 verification and limitations

Executed 2026-12-29 on Windows PowerShell, Python 3.14.7. Version 0.2.0.
The master specification, all prior architecture/ADR/security/design/roadmap and M1
verification documents were read. Original M1 tests remain, with the database version
assertion updated for migration 2. No user credential file was edited by this work.

## Actual checks

| Command (from repository root) | Actual result |
| --- | --- |
| `.\.venv\Scripts\python -m pip install -e ".[dev]"` | Editable 0.2.0 build/install succeeded |
| `.\.venv\Scripts\python -m pytest -q` | **77 passed**, 1 warning, 77.67 seconds |
| `.\.venv\Scripts\python -m ruff check .` | All checks passed |
| `.\.venv\Scripts\python -m ruff format --check .` | Final check: 43 files already formatted (includes exported OpenAPI JSON) |
| `.\.venv\Scripts\python -m mypy` | No issues in 23 source files |
| `.\.venv\Scripts\python -m pip check` | No broken requirements found |
| `.\.venv\Scripts\python -m scripts.evaluate` | **25/25** synthetic expected gates matched, 10 known blocked, **0 false-clear** |
| `.\.venv\Scripts\python scripts/readiness.py --smoke` | Authenticated public GitHub and provider metadata reachable; one zero-cost OpenRouter response, visible reply empty |

The synthetic evaluator initially failed during Windows temporary-directory cleanup.
It exposed a real SQLite handle leak: a connection context manager commits/rolls back
but does not close. Store now explicitly closes connections in a finally block;
the evaluator and a closed-handle regression test passed after the fix.

The remaining warning is StarletteDeprecationWarning for its httpx TestClient
integration recommending httpx2. It does not fail the tests. Production remains on
the requested httpx stack. No warning was suppressed to claim a clean test run.

A final configured-secret scan checked 53 non-ignored source/document/artifact files
against the four current credential values without printing those values: **0 matches**.
It excluded .env, virtual environment, data and tool caches. Runtime flags still
reported paid inference false and GitHub writes false.

Additional in-process smoke checks returned HTTP 200 for `/health`, `/openapi.json`
and `/docs`, with version 0.2.0 and 17 OpenAPI paths. Exported contract:
`docs/openapi.json`. This was ASGI TestClient verification, not a listening-port or
browser test. Linux/macOS, Python 3.12 and GitHub-hosted CI were not executed locally.
The local CI file covers tests/lint/format/types/dependencies/synthetic evaluation and
remains unpublished. `requirements.lock` captures the verified environment.

## Live results

See `readiness-results.json` for safe raw result metadata. All four credentials were
configured and proven loaded from .env at the final check. The actual Git ignore rules
exclude .env. No .git index exists in this directory, so tracked-file verification is
not applicable until the user initializes a repository.

- GitHub: HTTP 200 on public `python/cpython`, reported 4,983 primary reads remaining.
- Groq: authenticated metadata catalog reachable, 11 entries; free account tier unknown.
- Gemini: authenticated metadata catalog reachable, 50 first-page entries; free tier unknown.
- OpenRouter: authenticated `/key` HTTP 200; catalog 460 entries, 15 IDs with explicit
  zero prices. Exactly one smoke request to `openrouter/free`, cap 64 output tokens,
  no fallback, HTTP 200, reported 22 input + 64 output = 86 tokens and **cost 0**.
  No visible reply arrived within the cap. Useful visible generation and live
  structured-analysis behavior remain unverified. No retry was made.

Paid operations, credit purchases and GitHub writes were disabled throughout.
No Groq/Gemini inference or full live discovery/enrichment run was executed.
Dashboard prerequisites are in `provider-readiness.md`; metadata cannot prove billing
eligibility. The atomic smoke-attempt ledger must be retained.

## Implemented and exercised

- Controlled repository/issue queries, bounded pages/candidates, deduplication,
  public visibility, repository/license/activity/profile checks, source timestamps.
- SHA-pinned contribution/README/AGENTS/governance/health/template/workflow files,
  owner `.github` fallback inspection, constrained same-tree policy links.
- CLA/EasyCLA/DCO, assignment/approval and AI policy heuristics with precedence,
  conflicting/missing/inaccessible states and citations; observed recent PR checks.
- Current assignments, active/old/released claims, exact closing PRs including drafts,
  keyword-only matches and related closed/merged PRs. No age-only claim expiry.
- Community response/merge/newcomer/stale samples with windows, denominators and
  unknown metrics; public CI and release/push observations.
- Issue-evidence skill mentions, verified-path heuristic difficulty, separate weighted
  scoring factors and deterministic eligibility gates. AI never overrides a gate.
- SQLite migration/restart/persistence, atomic checkpoints and events, stale transition
  rejection, background worker, cooperative pause/cancel/resume and explicit budget
  increases, history/profiles/report/evidence routes and SSE sequence replay.
- ETag/304 caching, request/response/file limits, bounded GET retries, durable quota
  pauses and Retry-After parsing, provider auth blocks and usage reservations.
- Opt-in free-only structured analysis, model capability/price guards, no paid fallback,
  schema repair limit, citation validation, exact-input/prompt/model caching and safe
  no-model fallback. Missing keys/consent, quota/auth failures and malformed output tested.
- Origin/host/header protection, secret-safe validation and configuration, owner filters,
  injection patterns, unsafe URL/path and symlink exclusion, consent revocation and
  credential isolation in offline tests.

## Changed paths

New engine files under `apps/api/src/oss_agent/`:
`investigation.py`, `queries.py`, `security.py`, `intelligence.py`, `rate_limits.py`,
`routing.py`, `workflow.py`, `adapters/journal.py`, `adapters/investigation_github.py`.

Updated foundation files: `api.py`, `config.py`, `domain.py`, `adapters/storage.py`,
`adapters/http.py`, `adapters/providers.py`; `pyproject.toml`, `requirements.lock`,
`.github/workflows/ci.yml`, README and architecture/design/security/roadmap docs.
New ADR: `docs/adr/0002-durable-discovery.md`.

New checks: `scripts/readiness.py`, `scripts/evaluate.py`, `tests/conftest.py`,
`tests/github_fixture.py`, `tests/fixtures/discovery_cases.json`, `tests/test_milestone2.py`,
`tests/test_security_and_recovery.py`, and tests package marker. Existing
`tests/test_foundation.py` retains its scenarios with schema-version assertion 2.
New documentation/artifacts: discovery guide, provider readiness, this report,
readiness/evaluation JSON and OpenAPI export. No Git diff exists because this workspace
has not been initialized as a Git repository.

## Practical limits

1. Single local process only; no authentication or hosted tenant isolation. Owner IDs
   are a persistence boundary, not a hosted security claim. Secrets stay session/env-only.
2. Search and enrichment are bounded snapshots. External policies, unsupported formats,
   unusual language, unlinked/synonym conflicts and truncated data may require review.
   Even otherwise clean results keep an unlinked-work uncertainty; no issue is certified
   free. Conservative heuristics can produce false positives and missed interpretations.
3. Community author association is an imperfect maintainer proxy. Ratios/medians are
   sampled observations, not probabilities. Geographic preferences are advisory.
4. Difficulty is an uncalibrated estimate from verified issue-referenced paths; source,
   tests and dependencies are not executed. Unknown/over-threshold work remains visible.
5. Local RPM/TPM/RPD estimates are safeguards, not verified account quotas. Groq/Gemini
   inference remains disabled. Optional AI analyzes a small shared candidate batch,
   not every source or candidate; free availability and provider retention terms vary.
6. Cancellation cannot recall in-flight requests. Interrupted stages may repeat cached/
   conditional GETs; already charged calls stay charged. Rate pauses require reset time;
   consumed request budgets require an explicit increase to continue.
7. Known injection/secret patterns are defense in depth, not complete detection.
   There is no code execution or publishing surface. Public reports/cache are plaintext;
   retention reset is manual. Hosted deletion/tenant controls remain out of scope.
8. Evaluation is synthetic only: 25/25 is a regression result, not real-world precision/
   recall. The 20–30 real public examples and manual calibration are still outstanding.
9. No frontend, browser screenshots, accessibility/visual testing, autonomous coding,
   sandbox or GitHub write operations were introduced. No repository implementation
   code was copied from studied projects.

Follow `docs/discovery-guide.md` to run real public issue discovery with your own
credentials. Milestone 2 ends here; Milestone 3 frontend work has not started.
