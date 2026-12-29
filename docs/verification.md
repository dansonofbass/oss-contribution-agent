# Milestone 1 verification

Executed locally on 2026-12-29, Windows PowerShell, Python 3.14.7.
The workspace originally contained only the master prompt; no existing tests/code
were removed. Full installed dependency versions are in `requirements.lock`.

| Exact command | Actual result |
| --- | --- |
| `.\.venv\Scripts\python -m pip install -e ".[dev]"` | Successful editable wheel build/install, version 0.1.0 |
| `.\.venv\Scripts\python -m pytest -q` | **19 passed**, 1 warning, 2.49s |
| `.\.venv\Scripts\python -m ruff check .` | All checks passed |
| `.\.venv\Scripts\python -m ruff format --check .` | 22 files already formatted |
| `.\.venv\Scripts\python -m mypy` | Success, no issues in 14 source files |
| `.\.venv\Scripts\python -m pip check` | No broken requirements found |

An additional in-process FastAPI TestClient smoke check with a temporary database
returned HTTP 200 for `/health`, `/openapi.json` (6 paths) and `/docs`. This was not
a network/browser test. CI is configured for Python 3.12/3.14 on Linux but has not
run remotely. macOS/Linux setup and Python 3.12 were not locally exercised.

The one warning is StarletteDeprecationWarning: using httpx with Starlette's
TestClient is deprecated in favor of httpx2. It does not fail these tests. The
production adapters intentionally remain on the specified httpx stack; a future
test-client dependency migration needs separate compatibility validation.

## Verified scope

Synthetic, explicitly named fixture issues cover assignment blocking, duplicate
elimination, partial search, restart persistence, owner-scoped storage reads,
SQLite WAL/version migration, local origin/host/header protections, no echoed or
database-persisted UI secrets, disconnect/restart semantics, sanitized queries,
unavailable/unauthorized/quota/redirect upstream failures, malformed GitHub data,
unsafe source URLs, all three provider catalogs, denied consent, unknown free
eligibility, paid model rejection, bounded free inference with no paid fallback,
malformed model JSON, auth/quota stop behavior, fake provider and fabricated
evidence reference rejection, and secret-like input rejection before model calls.

## Remaining limits

- No live GitHub or model account validation; no inference spend or GitHub writes.
- No UI or browser/screenshot/keyboard/contrast verification; design contract only.
- One bounded issue-search page, no repository enrichment, policies, PR conflict
  detection, ranking, difficulty estimation or community metrics. Every unassigned
  result requires review. Full required scenario suite belongs to Milestone 2.
- Groq/Gemini support metadata discovery but cannot authorize free inference because
  account eligibility is unknown. No automatic model selection, smoke inference,
  fallback, Retry-After scheduling or persistent quota/circuit state.
- Reports persist; jobs, checkpoints, SSE and cancellation do not exist yet.
- Session-only UI credentials; environment keys reload at restart. No secure keyring
  persistence, hosted authentication or tenant isolation claim.
- CI file is local only, not published or executed on GitHub. Dependency consistency
  was checked; comprehensive vulnerability/license auditing remains future work.

Stopped at Milestone 1. See `roadmap.md` for later acceptance work.
