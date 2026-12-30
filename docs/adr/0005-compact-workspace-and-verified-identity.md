# ADR 0005: compact workspace and verified identity

Status: accepted, 2026-12-30.

Keep Next.js App Router, strict TypeScript, TanStack Query, the fixed-origin BFF,
FastAPI, durable journal, SQLite local mode and PostgreSQL hosted mode. Replace the
sidebar and layered CSS overrides with a compact five-route header and one token
system. Use original neutral blue-gray light/dark surfaces, thin borders, native
form controls, functional Lucide icons and accessible Radix inspector tabs.

Explore defaults to a full-width dense list. Explicit issue selection opens the
inspector beside it at large widths, or replaces it with a Back action on smaller
screens. URL run/issue state remains shareable within the owning session. Filters
and ordering use actual assessments; unknown values are preserved and confirmed
blocked issues remain separated. Fork links open GitHub's own UI; no write adapter
or mutation permission is introduced.

Saved profiles remain durable API objects. The currently selected profile is kept
in the existing in-memory query cache across navigation, never browser storage.
Loading or saving a profile updates that selection; starting a search materializes
normalized tags and sends the actual profile to the existing engine. Reloading may
require explicitly selecting the saved profile again.

GitHub OAuth already verified /user but discarded its public identity. Persist only
verified login, a strictly allowlisted GitHub avatar URL, verification timestamp
and bounded expiry in existing owner-scoped provider_state. Add a typed read-only
status endpoint. It exposes identity only while both a credential and unexpired
verification are present. Replacing a PAT or disconnecting clears the identity.
No credential is returned. No schema migration is required.

Bootstrap one guest session before parallel page requests. A 401 clears private
client cache and requires an explicit reload; never silently replay a mutation in
a replacement session. Hosted advancement uses the existing returned RunView and
one event-log read per five-second cycle, instead of duplicate polling. Respect
Retry-After. Local progress retains SSE and replay cursors.

Model Lab requires a freshly entered OpenRouter key in this UI session, verified
zero-priced structured model selection, public-data consent and one-call intent.
Its three synthetic cases show actual validation and unknown usage as unknown.
No real inference is performed by automated tests. Existing provider and ledger
safeguards remain authoritative.

Frontend and backend both require manual redeployment. Existing project settings,
.env, deployment toggles, billing, callback and credential configuration are unchanged.
