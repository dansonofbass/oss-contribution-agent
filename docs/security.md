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
