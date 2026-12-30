# Current architecture

Fieldwork 0.4 retains the modular monolith and two runtime surfaces. Local mode is
SQLite/one worker/SSE; hosted preparation is PostgreSQL/opaque guest sessions/
encrypted TTL BYOK/request-driven bounded advance. Domain matching/gates remain
deterministic and provider-independent. Explicit typed advisory tasks are optional;
OpenAPI generates the frontend contract. No repository execution or runtime writes.

See [ADR 0004](adr/0004-hosted-read-only-fieldwork.md) for actual dependency and
sequence diagrams, [scoring](scoring-and-evaluation.md) and
[deployment runbook](vercel-deployment.md). Older local-only sections below describe
prior milestones; hosted preparation now supersedes their deferral, while actual
cloud deployment/integration remains pending.

## Historical implementation details

# Architecture

## Current Milestone 3 frontend

`apps/web` is the local Next.js workspace. Its typed client uses the exported OpenAPI
schema; independent reads share TanStack Query. A loopback-only same-origin route
handler bridges requests and SSE while preserving origin/mutation protections.
Browser state contains reports, draft profiles and theme preferences, never saved
credentials. Credential submission bypasses query/mutation caches.

Backend migration 3 adds owned saved assessments. Typed read models make existing
run/history/profile/settings/provider responses explicit. No workflow rewrite or
upstream write capability was added. See [ADR 0003](adr/0003-investigation-workspace.md),
[startup](frontend-setup.md), [verification](milestone-3-verification.md), and
[screenshot inspection](screenshots/README.md).

Milestone 3 readiness used one public GitHub investigation (resumed after a 422
scope failure) and one separately approved free structured-output attempt. Its
inference failure is documented; no ledger was deleted or retried.

## Milestone 2 engine structure (retained)

`investigation.py` defines versioned run/evidence/report/state contracts.
`queries.py` builds controlled searches. `intelligence.py` implements deterministic
policies, claims, PR relations, community calculations and scoring.
`adapters/investigation_github.py` owns public-only bounded HTTP, pinned document
reads, safe one-hop policy links, ETags and quota metadata. `adapters/journal.py`
persists jobs/events/checkpoints/evidence/cache/usage with migration 2.
`routing.py` owns opt-in free-only structured interpretation and fallback.
`workflow.py` composes the state machine and one background worker. `api.py` exposes
profiles/history/runs/SSE/controls/reports/evidence/connections.

Flow: VALIDATE → QUERY_PLAN → REPO_DISCOVERY → ISSUE_DISCOVERY → FILTER_DEDUP →
ENRICH → POLICY → CONFLICT → COMMUNITY → RANK → OPTIONAL_LLM → REPORT → AWAIT_SELECTION.
These are persisted transitions, not estimated percentages. See
[ADR 0002](adr/0002-durable-discovery.md) for recovery and provider decisions.

M1 modules and `/discovery` remain compatible; the new investigation report schema
is version 2. No frontend, coding runner, publishing or hosted authentication exists.
See [discovery guide](discovery-guide.md), [verification](milestone-2-verification.md)
and [provider readiness](provider-readiness.md). Only one server process per database.

## Foundation history

For Milestone 2, rediscovered installed skills and applied `vercel:verification`
to the API → worker → data → SQLite → report story, and `vercel:env-vars` to credential
loading, server-only secrets and blank templates. The project's ignored .env contract
takes precedence over Vercel-specific file/deployment conventions. Previously read
`vercel:react-best-practices` remains the design contract guidance; no TSX is edited.
Dedicated Python/FastAPI, security/testing, frontend-design and anti-AI-slop skills
were not installed. Browser/computer-use skills are not applicable without a UI.
No skills, agents or remote scripts were installed/spawned. No repository AGENTS.md
was present. The specification's quality/security criteria govern missing skills.

Milestone 1 is a local-only modular monolith. `domain.py` owns validated contracts and
ports; `application.py` performs deterministic no-model discovery; `adapters/` owns
fixed-origin HTTP and SQLite. `api.py` composes dependencies and the local boundary.
`gateway.py` validates model evidence references. No downloaded repository code is executed.

Request -> validated Profile -> bounded GitHub GET search -> deduplication and
conservative assignment gate -> evidence-backed Report -> SQLite -> response.
The synchronous discovery endpoint is intentionally temporary: durable jobs, workflow
checkpoints, cancellation, SSE and full enrichment belong to Milestone 2.

## Plan and boundaries

1. Inspect empty workspace and skills; record decisions and UI contract.
2. Implement typed ports, configuration, credential handling and provider guard.
3. Implement GitHub search and no-model report persistence.
4. Verify through offline HTTP mocks, lint, formatting and strict source type checks.

No frontend, sandbox, publishing adapter, paid mode or hosted authentication exists.
The starter Profile supports request, language and difficulty threshold only; richer
filters and ranking are deferred. Difficulty is always unknown at this stage.

## Skill discovery

Searched installed `SKILL.md` files under the local Codex skill/plugin directories.
Read `vercel:react-best-practices` and applied server/client boundary, minimal bundle,
parallel fetch and no browser secret-storage guidance to the future design contract.
There are no TSX edits to review in Milestone 1. Dedicated frontend-design,
anti-AI-slop, accessibility, FastAPI, security and testing skills were unavailable.
The product specification supplies those criteria. Browser skills are deferred with UI.

## External documentation

Consulted official documentation on 2026-12-29; no account/model smoke calls made.
Model examples in the master prompt are not assumed valid or free:

- [GitHub search](https://docs.github.com/en/rest/search/search) and
  [rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).
- [Groq models](https://console.groq.com/docs/models) and
  [account-dependent limits](https://console.groq.com/docs/rate-limits).
- [Gemini model catalog](https://ai.google.dev/api/models) and
  [pricing and data-use terms](https://ai.google.dev/gemini-api/docs/pricing).
- [OpenRouter catalog](https://openrouter.ai/docs/guides/overview/models),
  [free routing](https://openrouter.ai/docs/cookbook/get-started/free-models-router-playground).
- [FastAPI local server](https://fastapi.tiangolo.com/deployment/manually/).

Documentation cannot verify an individual installation's free plan. Groq/Gemini catalogs
therefore never authorize inference. OpenRouter requires both a free ID and explicit
zero prompt/completion catalog prices. No hardcoded model selection or paid fallback.


## Compact workspace revision

ADR 0005 preserves the deployed architecture. The new typed GitHub identity read
model uses the existing owner-scoped provider_state store; labels are materialized
from fetched issue data in new assessments. Legacy reports default to an empty label
list. Neither change needs a migration. Both web and API must be manually redeployed.
Guest bootstrap, client cache expiry and hosted polling fixes live in the existing
React/BFF workflow; they do not remove bridge, origin, quota or lease enforcement.
