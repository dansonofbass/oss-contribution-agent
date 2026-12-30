# Current hosted preparation security boundary

**NOT DEPLOYED; no production security certification.** ADR 0004 supersedes older
local-only statements below. Hosted runtime never seeds owner environment keys.
Opaque server-created guest sessions, exact origin/host and authenticated BFF,
owner-scoped journal lookups, encrypted one-hour BYOK vault, transactional leases/
fences/reservations and conservative ingress/read/LLM quotas are implemented.
GitHub App is empty/disabled; mock web flow uses PKCE/state/replay protection and
cookie rotation, local-only device flow honors interval/backoff/expiry/denial.
Disconnect removes local credential use; provider-side grant revocation is manual.

Production script CSP uses unpredictable per-request nonces, with dynamic rendering;
Next and next-themes receive nonce. Styles retain unsafe-inline for layout/theme
compatibility; scripts have no production unsafe-inline or eval. Repository/model
text is escaped and untrusted; code is not cloned or executed. Promising does not
mean available. No model can weaken blockers or perform GitHub actions.

Migrations are explicit, not startup work. PostgreSQL uses provider pooling plus
short closed transactions; credentials/URLs remain server-only. Missing required
settings return safe unavailability and never local SQLite fallback. Cleanup removes
expired vault/session/cache rows on guest creation. Run/profile retention remains
an operator responsibility; unauthenticated guest access expires after 24 hours and
cannot recover a lost session. Backups can retain encrypted ciphertext; protect the
independent encryption key and revoke/rotate at providers after compromise.

Hosted semantics are tested with isolated SQLite/new API instances. Real PostgreSQL,
Vercel invocation/cookie/DB flow, real App authorization and rotated-key model checks
must be verified before public production use. No public-service load/penetration
certification, browser/device matrix or calibrated acceptance probabilities claimed.
See [deployment/runbook](vercel-deployment.md), [ADR 0004](adr/0004-hosted-read-only-fieldwork.md),
[final verification](final-verification.md). Existing .env and prior readiness ledgers
remain local; this task makes no live outbound call with their keys.

## Historical local implementation notes

# Local threat model and limitations

## Milestone 3 browser boundary

The web server binds to 127.0.0.1:3000. Its API bridge validates a loopback destination,
allowlisted path, original Host, matching Origin and mutation header. Cross-site/null
origins are rejected. Forwarded host/authorization/cookie headers are not trusted or
forwarded. SSE is streamed and responses are no-store. Backend protections remain.
This is local browser-origin protection, not hosted authentication.

Provider keys never enter the web environment, generated schemas, SSR props or browser
storage. Password forms are transient, cleared after submit and bypass mutation/query
caches. Browser tests verify this with synthetic credentials. Only the theme persists
in localStorage. Consent failures roll back the visible toggle. Source text is escaped;
external links are HTTPS GitHub-only and use noopener/noreferrer. The CSP denies framing
and production eval, but inline script/style allowances remain for Next/theme behavior.

Saved issues use migration 3 and require an existing owned assessment. They are local
bookmarks, never GitHub claims or writes. Typed metadata responses do not echo secrets.
Older reports may show Unknown for newly added optional factual fields; history is not
reconstructed. Dependency auditing and axe/browser checks do not constitute a full
security audit or WCAG certification. See ADR 0003 and the milestone verification report.

## Milestone 2 additions

One local server owns a SQLite worker. Migration/checkpoint/event/report commits are
transactional. Cancelled jobs cannot commit stale stages. Secrets stay environment/
session-only; provider health/usage is metadata. Tests blank real credential environment
variables and use HTTP mocks. Incoming profile token patterns and known configured
secret values are rejected. No .env values were modified by implementation work.

Public visibility precedes repository enrichment. HTTP origin is fixed to GitHub;
redirects and environment proxies are disabled. Reads have timeouts and request/page/
file/output bounds. Policies are pinned to commits; symlink blobs are excluded.
One-hop policy links are read only from the same verified public tree. Arbitrary
external policies remain unknown review requirements. No private repository support.

AI requires global and per-run public-data consent. Current key/consent are rechecked
before sending; an in-flight request cannot be recalled. Known injection patterns
suppress AI; this is not a general injection-proof classifier. Output is schema/citation
validated, with one bounded repair and no tools. Model text cannot alter deterministic
gates, credentials, URLs, paths or commands. Reservations count uncertain calls after
restart. Auth/quota blocks persist until replacement/reset time, with no rotation or
paid fallback. Optional provider failures do not prevent a deterministic report.

Reports cannot certify absence of unlinked work or interpret every policy. Community
identities are proxies, not verified roles. SHA pinning makes evidence reproducible,
not trusted. Ownership filters do not provide authentication or tenant isolation.
Use loopback only. To erase public report/cache data, stop the server and remove the
database plus WAL/SHM sidecars. Preserve the smoke-attempt ledger to keep its at-most-one
guarantee. No retention auto-delete is enabled.

## Foundation controls (still applicable)

Bind only to 127.0.0.1. Host allowlist mitigates DNS rebinding. Origin checks and a
custom required mutation header prevent ordinary malicious webpages from changing
local state; CORS is not enabled. No cookies are used. These controls do not stop
other local processes or compromised browser extensions. Never expose this API to
a LAN/public network. Hosted users and authentication are not implemented.

Secrets use environment variables or session memory; .env is ignored and must have
user-only OS permissions. Python memory is not securely zeroized. No secret is
returned, persisted in SQLite or sent to a model. Validation errors omit raw input.
HTTP bodies/errors are not logged; startup disables access logs. Do not enable HTTP
debug logging. Reports and user requests may contain sensitive text: the application
is for public evidence only. Stop the server and delete data/ to remove stored reports.

Provider output is untrusted schema-validated text, with evidence IDs checked against
the supplied set. No tool execution exists. Secret-pattern checks are defense in depth,
not a comprehensive detector. Prompt injection detection is not claimed. Consent and
input minimization are mandatory at future application integration boundaries.

No arbitrary URL fetching, checkout, patch, shell runner or GitHub publishing exists.
Approval/publishing/sandbox/hosted tenant testing belongs to the milestones introducing
those capabilities. Current SSRF/path/symlink tests cover read adapters only. Live
connectivity/missing-key results are documented separately. The worker pauses on
429 and rate-limit 403 with reported reset/Retry-After. Other 403 responses remain
unavailable evidence or a safe pause.


## UI redesign additions (2026-12-30)

The earlier local-only sections describe the original milestone. Hosted isolation,
bridge/session cookies and encrypted one-hour BYOK storage remain governed by ADR
0004. ADR 0005 adds an owner-scoped public GitHub identity endpoint with expiry and
PAT-replacement/disconnect invalidation. Only GitHub /user supplies identity; avatar
URLs must be HTTPS avatars.githubusercontent.com/u/{verified ID}. The browser CSP
permits that image host, without expanding script or backend destinations. Browser
image requests reveal the viewer IP to GitHub; avatars carry no API credentials.

Runtime session bootstrap precedes parallel page queries. A 401 discards private
cached data and prompts a new session, without retrying mutations automatically.
No API keys enter query/mutation caches, localStorage, sessionStorage or responses.
Theme storage is the sole intentional browser persistence. Current-profile state
is in memory; saved profiles and reports remain owned server records.

Model Lab requires a newly entered key, verified free model and explicit intent.
Metadata success does not prove inference, account entitlement or response validity.
Real production login and newly keyed inference require owner action; synthetic
browser tests do not establish those external results.
