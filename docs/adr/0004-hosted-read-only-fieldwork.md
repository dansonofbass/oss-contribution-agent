# ADR 0004: read-only Fieldwork, local worker and hosted bounded advancement

Accepted 30 December 2026; supersedes roadmap deferral of hosted preparation, not
the runtime read-only boundary. Existing SQLite data/schema 3 remain supported.

## Dependency direction

Domain/contracts and matching/eligibility do not import provider SDKs. Application
orchestration uses GitHub, journal and credential interfaces. Optional routing is
imported only for an opted-in AI stage. AI has no GitHub/network tools and cannot
change blockers or legal/assignment requirements. All public facts are fetched by
deterministic GitHub code. Advisory tasks carry kind, minimized evidence, citations
and prompt version; cache keys also include model and exact minimized input.

```mermaid
flowchart LR
  UI[Next UI / typed contracts] --> BFF[Allowlisted server bridge]
  BFF --> API[FastAPI / verified owner]
  API --> Workflow[Application / checkpoints]
  Workflow --> Core[Domain / policy / fit gates]
  Workflow --> GH[Fixed-origin public GET adapter]
  Workflow --> Journal[Transactional journal interface]
  Workflow --> AI[Optional typed advisory / free router]
  AI --> Model[Existing OpenRouter metadata / validation adapter]
  Journal --> Local[Local SQLite / one worker]
  Journal --> Hosted[Hosted PostgreSQL / request leases]
```

## PostgreSQL reuse and execution

Reuse the existing journal operations through a small explicit PostgreSQL dialect
adapter, not a separate workflow implementation or SQLite-in-/tmp. Tables/parameters
are fixed; conflict keys are enumerated; rows retain tuple/named access for existing
journal code. Schema deployment is a separate versioned transactional migration.
Provider-pooled connections close per transaction. A global transaction advisory
lock preserves single-writer semantics conservatively; scale is deliberately limited.

Hosted mode disables Worker/SSE. One authorized advance request obtains a durable
90-second lease with idempotency key. It executes one stage and at most three
uncached GETs under a 25-second asynchronous deadline. Large stages replay cached
reads, yielding minimized source state without advancing stage prematurely. Missing
optional reads are cached too so they cannot cause an endless yield/retry loop.
Stage updates compare expected stage/status; lease tokens fence stale checkpoints
and outbound charge reservations. Expired lease recovery is safe; uncertain sends
remain charged. Local mode retains existing checkpoint recovery and SSE.

```mermaid
sequenceDiagram
  actor User
  participant UI
  participant BFF
  participant API
  participant DB
  participant GH as Public GitHub
  User->>UI: Set profile / search
  UI->>BFF: POST run (same origin)
  BFF->>API: Bridge secret + opaque guest session
  API->>DB: Validate session, reserve creation, persist queued run
  UI->>BFF: Poll / advance with idempotency key
  BFF->>API: Verified session, fixed origin
  API->>DB: Acquire expiring lease / reserve reads
  API->>GH: Bounded public GETs only
  GH-->>API: Facts / quota / missing evidence
  API->>DB: Cache, fenced stage CAS, evidence / events
  API-->>UI: Partial state / eventual report
  User->>UI: Close tab
  Note over UI,API: No new advancement; in-flight unit may finish
  User->>UI: Reopen
  UI->>BFF: Read durable state, resume polling
```

## Sessions, credentials and authentication

Hosted never seeds credentials from installation environment fields. Backend data
routes require bridge authentication plus an opaque high-entropy server-created
guest token. Store only its HMAC and owner mapping; browser receives only a Secure,
HttpOnly, SameSite=Lax __Host cookie. Every object lookup rechecks owner. Next strips
spoofed internal/auth headers, validates fixed original Host/Origin and requires a
custom header on browser mutations. All API targets are fixed, HTTPS Vercel origins
in hosted mode and loopback in local mode. Direct unauthenticated API data access is
denied. Body, ingress, session/global read/run/LLM budgets bound abuse.

Hosted BYOK uses established Fernet encryption, an independently supplied key and
one-hour TTL. Secrets never enter browser caches, URLs or responses. Disconnect/
logout deletes vault entries; expiry is enforced on each read, cleanup on guest
creation removes expired records/cache. DB backups can retain ciphertext; encryption
key compromise requires provider revocation/rotation. Durable profile/run data has
no automatic deletion schedule yet; deployment owner must enforce retention.

GitHub App remains disabled/empty. Web flow: exact callback, session-bound one-use
state, S256 PKCE, server exchange, verified /user, cookie rotation. Local Device Flow
has bounded interval/backoff/expiry/denial/cancellation. Access expires within the
vault hour; reauthorization is chosen instead of retaining refresh tokens. Provider
revocation is an explicit GitHub Settings action; disconnect revokes local use only.

## Models and product decisions

No paid fallback, hidden retries, tools, plugins or automatic purchases. Models are
selected from dynamically verified explicit zero-priced free catalog entries with
required capability; 1600 bounded output tokens include possible reasoning overhead.
Invalid, empty, fabricated or unsafe output yields deterministic fallback. At most
one inference reservation per investigation batch prevents uncertain-send replay.
Model Lab separates visible MODEL_OK from assigned/approval and unknown-policy
synthetic cases. Reported unknown cost stays unknown. No live calls were authorized
for this implementation task. Groq/Gemini remain metadata-only.

The four-item navigation is Explore, Profile, Saved, Settings; history is contextual.
Original paper/forest design is retained and made more compact, with direct issue/
repository links, provisional fit coverage, effort confidence and useful next steps.
Advanced sources/logs remain collapsed/offscreen by default. UI gate names are
Requires approval / Promising; legacy NEEDS_APPROVAL/CANDIDATE wire values remain
accepted for existing reports, never meaning confirmed available.

Per-request CSP nonces protect scripts in production. Next/theming receive the nonce;
authorization is in handlers/API, never the CSP proxy. Style unsafe-inline remains
for component/theme layout compatibility; production eval and inline-script wildcards
are removed. Dynamic rendering is the explicit performance tradeoff.

## Verification boundary

Local regression and production Chromium use isolated synthetic transports. Hosted
semantics use new API instances sharing test SQLite; PostgreSQL has a separate
opt-in/CI integration test. No Vercel deployment, live App authentication, real model
readiness or production certification is implied. See the final verification report.
