# ADR 0003: local investigation frontend and additive API read models

Status: accepted for Milestone 3. Preserve ADRs 0001/0002 and the modular monolith.

## Architecture

Use Next.js App Router, React, strict TypeScript, Tailwind, TanStack Query, functional
Lucide icons and a small accessible Radix Tabs wrapper. The wrapper follows the
shadcn compositional pattern with original styling; no third-party product UI or
template is copied. Use system fonts and an original SVG brand mark; no external
fonts, stock art, analytics, deployment or paid services are required.

Server-render the static shell and use focused client components for data/forms.
Parallel independent queries share an in-memory cache. Report/run/issue selection
uses URL identifiers. SSE invalidates run/history queries; local polling is a recovery
path. Cached sequence cursors deduplicate and order events. A historical pause in a
replayed log does not end the feed; current server state is checked at stream EOF.
Explicit pause/cancel/resume remain backend operations, distinct from disconnecting
the browser feed. Mobile list/detail navigation restores keyboard focus.

The same-origin `/api/backend/[...path]` bridge has a fixed loopback destination,
route allowlist, original-Host/origin checks, custom mutation header and no-store
responses. It streams SSE without buffering. Next can normalize its internal URL to
localhost; therefore validate the original Host independently and compare Origin
against that trusted host. Never trust forwarded host headers or arbitrary targets.
This retains the backend's origin/header protection and avoids broad CORS changes.

`OSS_API_ORIGIN` is server-only and permits HTTP loopback origins only. No provider
credential is configured in the Next app. Credential entry uses transient uncontrolled
password inputs, clears on submission, and bypasses mutation/query caches. The browser
never receives a saved key. Only color theme may persist in browser storage.
Consent is explicit at installation and run level, with immediate UI intent and rollback
on a failed mutation. Metadata reachability is never labeled inference readiness.

## Additive backend support

Generate TypeScript schema types from the exported OpenAPI contract. Add typed read
models for history, run status, profiles, settings, connection metadata and saved issues.
Pydantic responses materialize defaults; presentation types make those serialized
defaults required while retaining nullable unknown values. Requests still use the
existing profile/run schemas and are validated by the backend.

Migration 3 adds an owner/issue-keyed local bookmark table referencing an existing
owned assessment. PUT validates the source run/assessment; GET/DELETE are owner-scoped.
No upstream GitHub mutation occurs. M1 reports and M2 jobs remain intact. Added
assessment timestamps/language are factual optional fields; older reports retain
Unknown when those values were not stored. Response schema remains investigation v2.

The live readiness run exposed a query-level HTTP 422. Inaccessible/invalid/truncated
search queries now retain unavailable evidence and an incomplete-coverage caveat while
other queries continue. Auth/quota failures still pause safely. Source URLs for new
reads include their actual query parameters for reproducibility. Legacy evidence
snapshots are not reconstructed or relabeled as newly fetched.

## Design and quality

Fieldwork is an editorial investigation desk: warm paper/ink, one forest-green accent,
precise sans/mono hierarchy, restrained borders and small corners. Use a compact rail,
search brief, real stage strip, sortable table and evidence inspector. No decorative
metrics, gradients, chat bubbles, glow or placeholder contribution controls.

Gate text distinguishes blockers, approval requirements and uncertainty. Fit and
difficulty never imply permission. Metric values retain actual sample denominators,
window and missing coverage; absent values are Unknown. Display raw source excerpts
as escaped text, and permit external source links only to HTTPS GitHub/API GitHub.

QA uses Vitest/Testing Library and Playwright with an isolated FastAPI/SQLite instance
and explicitly synthetic HTTP fixtures. No real credentials or remote calls enter
routine browser tests. Windows test servers are spawned directly and stopped through
owned process handles, avoiding shell process-tree teardown issues. Real-report visual
QA separately reads the existing live report, never creates another investigation.

Only local production builds are supported; there is no hosted authentication,
tenant isolation, coding runner or publishing adapter. CSP disables framing and
production eval but retains inline script/style allowances needed by this Next/theme
setup; nonce-based hardening remains a future task before hosted use.
