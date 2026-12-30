# Current product scope: Fieldwork 0.4

The final implementation prompt supersedes earlier milestone stopping rules.
Read-only discovery, simplified UI, Model Lab, hosted PostgreSQL/storage/session and
bounded advancement preparation are implemented. Actual Vercel deployment, database
provisioning/free-account confirmation, real GitHub App registration/login and new
rotated-key structured tests are external next steps, not completed claims.
Autonomous coding and runtime publishing remain excluded. See final-verification.md.

## Historical milestone checklist

# Milestone checklist

- [x] 1. Inspect workspace and skills; record architecture/ADRs and security limits.
- [x] 1. Typed domain/adapter contracts, validated config, session BYOK store.
- [x] 1. Groq/Gemini/OpenRouter metadata adapters, guarded gateway, offline fake.
- [x] 1. Fixed-origin GitHub GET search, mocked no-model end-to-end report.
- [x] 1. SQLite WAL/versioned migration, local FastAPI/OpenAPI and settings contract.
- [x] 1. Design specification, setup, offline tests and verification report.
- [x] 2. Advanced profiles, bounded repository/issue queries and deduplication.
- [x] 2. Public-only enrichment, SHA-pinned repo/owner documents and safe policy links.
- [x] 2. CLA/DCO/assignment/approval/AI policy and recent PR-check inspection.
- [x] 2. Assignment/claim/release and related open/draft/closed/merged PR evidence.
- [x] 2. Community samples/denominators, skill evidence and heuristic difficulty/rank.
- [x] 2. Conservative gates with explicit missing/incomplete/unlinked-work caveats.
- [x] 2. Durable jobs/checkpoints/events/reports, pause/cancel/resume and SSE replay.
- [x] 2. ETags/cache, bounded retries, durable budgets and rate-limit pauses.
- [x] 2. Opt-in verified-free structured analysis, schema repair/citation checks,
      usage reservations, injection rejection and no-model fallback.
- [x] 2. Readiness audit, offline unit/integration/security/synthetic evaluation,
      setup documentation and current verification report.
- [ ] Later evaluation: 20–30 manually labeled real public examples with timestamps;
      real-world conflict precision/recall and difficulty calibration remain unmeasured.
- [x] 3. Next.js/strict TypeScript/Tailwind investigation workspace and light/dark themes.
- [x] 3. Profile filters, sortable results, evidence/policy/community inspector.
- [x] 3. Real API/SSE, durable progress/history, pause/cancel/resume and reconnect.
- [x] 3. Saved profiles, report comparisons and persistent owned saved assessments.
- [x] 3. Masked BYOK connections, metadata-only tests, free-model catalog and consent.
- [x] 3. Frontend unit/integration, browser/axe tests, production build, responsive
      screenshots and backend regression checks; readiness and setup documented.
- [ ] 4. Isolated coding runner, scoped patch planning and tests.
- [ ] 5. Explicit destination/diff approvals and controlled draft publishing.
- [ ] 6. Accessibility/performance, reproducible demo, real labeled evaluation,
      dependency/license audit and packaging polish.

Hosted architecture is tracked in ADR 0004. Existing production frontend/backend
are reachable; the ADR 0005 redesign awaits manual redeployment. Actual guest
connectivity and remaining OAuth/inference checks are in ui-redesign-verification.md.
Groq/Gemini inference remains disabled pending safe entitlement verification. No
untrusted repository execution or GitHub publishing was introduced. The separately
approved structured smoke returned zero cost but failed output validation; AI readiness
must not be inferred from successful metadata or HTTP status alone.
