# ADR 0002: bounded evidence workflow, one worker, fail-closed interpretation

Status: accepted for Milestone 2. Supersedes the temporary workflow decisions in ADR 0001.

## Decisions

Keep the modular monolith and typed explicit state machine. A single asyncio worker
claims queued jobs from SQLite. No LangGraph/Redis/Celery is necessary for a linear
read-only investigation. Migration 2 transactionally adds runs, events, evidence,
assessments, profiles, cache, provider health and usage reservations. Existing M1
reports are preserved. The M1 migration test's version assertion advances from 1 to 2.

Each successful stage atomically commits its checkpoint, evidence and ordered event.
Final assessments/report commit with AWAIT_SELECTION. Compare-and-set prevents stale
stage commits after cancellation. Read calls are idempotent and conditionally cached.
An interrupted stage may repeat GETs; its already charged requests are not refunded.
Interrupted running jobs pause on process restart and require explicit resume.
Cancellation is cooperative at request/stage boundaries. It cannot retract a request
already sent. SSE replays persisted sequence IDs and follows new events; no percentages.

Only one server process/worker per SQLite file is supported. Do not use uvicorn
multi-worker mode. Hosted authentication, tenant isolation and distributed leases
remain outside scope. Owner IDs scope storage reads, not a claim of multi-user safety.

GitHub search is bounded by queries/pages/candidates. Repository-discovered targets
feed issue discovery. The public visibility check precedes repository enrichment.
No private repositories, arbitrary URLs, redirects, cloned code or host scripts.
Policy reads use a pinned commit and enumerated non-symlink paths. Organization/owner
`.github` documents are read only after public visibility is confirmed. External
policy links remain explicit review requirements. REST covers tested relations;
GraphQL is deferred because it adds no required capability in this bounded engine.

All factual gates are deterministic. Assignment, active self-claim, explicit closing
PRs (including drafts), merged closing duplicates and detected AI prohibitions block.
Keyword-only similarity is not a confirmed conflict. CLA/DCO/approval/assignment rules
require user/maintainer action, never automatic legal assent. Missing/incomplete
evidence cannot clear an issue. Bounded reads cannot rule out unlinked work, so current
reports conservatively retain a review condition even when fetched pages are complete.

Ranking uses separate 35/25/25/15 skill/clarity/community/freshness factors; if any
factor is unknown the composite is unknown. Difficulty uses issue-referenced paths
verified in a pinned tree and remains a heuristic; no source/test execution occurs.
Community ratios and medians include actual fetched denominators and configured
windows; author association is an imperfect maintainer proxy.

## Provider routing

Metadata catalogs establish capability, not account entitlement. Groq/Gemini remain
metadata-only because no safe account free-tier proof exists here. The eligible
inference route is OpenRouter with a free ID, zero reported prices, supported structured
outputs, explicit global and per-run data consent, and no fallback array. Provider
routing sets zero maximum token prices, disables provider fallbacks and requests
supported parameters. There is no paid toggle, purchase action or write adapter.

Usage is reserved before each outbound call (including the single schema repair).
An uncertain/interrupted call still consumes a budget slot. Local conservative
caps are 5 RPM, estimated 8,000 TPM and 40 requests per rolling day, plus at most
6 discovery calls per run (default 2). These are local safeguards, not claims about
an account's allowance. Provider-reported usage/limit headers are stored when present;
unknown quota is never fabricated. Auth errors disable until credential replacement;
429 honors Retry-After, temporary failures open a 60-second circuit; no key rotation.
Optional AI failure yields the deterministic report with an explicit caveat.

AI sees only selected public excerpts. Known injection patterns are rejected,
known credentials/token patterns redacted, output schema and evidence IDs validated.
One bounded repair is allowed; hallucinated references immediately reject the output.
Interpretation is cached by exact minimized input (including pinned sources), model
and prompt version. AI text/difficulty never changes a deterministic eligibility gate.

## Patterns studied, no implementation reused

Inspected project READMEs and license declarations, 2026-12-29:

- [GitSense](https://github.com/he-yufeng/GitSense): separate discovery/filter/ranking
  and explicit public community signal denominators. Its repository declares MIT.
- [OpenHands SDK](https://github.com/OpenHands/software-agent-sdk): explicit events,
  tool/workspace/provider boundaries; [MIT license](https://github.com/OpenHands/software-agent-sdk/blob/main/LICENSE).
- [SWE-agent](https://github.com/SWE-agent/SWE-agent): configured action/observation
  interfaces and isolation boundary; [MIT license](https://github.com/SWE-agent/SWE-agent/blob/main/LICENSE).
- [Agentless](https://github.com/OpenAutoCoder/Agentless): staged localization before
  repair/validation; [MIT license](https://github.com/OpenAutoCoder/Agentless/blob/main/LICENSE).
  Localization/repair execution stays deferred to Milestone 4 here.

No code, assets, dependencies, paid-service assumptions or benchmark claims copied.
Sources inform concepts only; this implementation remains original MIT code.

Official references: [GitHub timeline](https://docs.github.com/en/rest/issues/timeline),
[contents](https://docs.github.com/en/rest/repos/contents),
[conditional requests and quotas](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api),
[OpenRouter free variants](https://openrouter.ai/docs/guides/routing/model-variants/free),
[OpenRouter limits](https://openrouter.ai/docs/api-reference/limits),
[Groq limits](https://console.groq.com/docs/rate-limits),
[Gemini account billing tiers](https://ai.google.dev/gemini-api/docs/billing).
