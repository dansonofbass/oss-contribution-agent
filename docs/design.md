# Investigation workspace design contract

## Current redesign

The compact five-route header, neutral blue-gray palette, dense result rows and
responsive inspector supersede the original sidebar treatment below. See
[ADR 0005](adr/0005-compact-workspace-and-verified-identity.md) and the
[redesign verification report](ui-redesign-verification.md). Screens use real API
data; test screenshots are explicitly synthetic. Native controls and Radix tabs
retain keyboard semantics. Both modes share hierarchy, spacing and focus styles.

## Historical Milestone 3 decisions (superseded visual treatment)

UI working name: Fieldwork, an editorial investigation desk. Keep the existing warm
paper/ink tokens with a restrained forest-green accent. Sidebar 208px; workspace
header, labeled search and profile drawer, actual stage strip, compact result table,
and adjacent inspector. No synthetic activity totals. Use system sans/mono, small
uppercase section labels, square 4px corners and generous margins around dense data.
Light and dark share spacing and hierarchy. Gate labels always include text.

Routes: `/` discovery, `/profile` profile and advanced filters, `/history` persisted
runs and saved filters, `/saved` saved assessments, `/settings` BYOK connections.
Run selection is in URL `?run=...`; issue selection is `?issue=...`, so refresh/back
restore context. At 1024px and below, selected inspector replaces the list with a
Back control; 390/360px navigation wraps into a compact bar. Touch targets >=44px.

Next.js App Router keeps the shell/layout on the server. Focused client components
share TanStack Query with no persistence plugin. Generated OpenAPI contracts own
request/response types; runtime HTTP errors are mapped to safe actionable messages.
A fixed-loopback Next route handler streams SSE and preserves origin/mutation-header
checks. No provider credentials enter environment variables in the Next app. Password
inputs are transient and cleared on submission; key mutations bypass query caches.
Only the color theme may use browser storage. Saved issues require migration 3 and
owned backend endpoints; no button pretends these previously existed.

Tabs use accessible Radix primitives in a small shadcn-style wrapper with original
styling; native controls handle ordinary forms. Lucide icons are functional only.
Empty/offline/invalid/quota/paused/reconnecting states are real product states, with
retry/resume controls that call implemented endpoints. AI interpretation is optional,
the verified model catalog loads only through explicit provider testing, and no model
selection suggests account free-tier eligibility for Groq/Gemini.

Validation: strict TypeScript, ESLint, Vitest/Testing Library, Playwright (including
axe checks), production build and backend regressions. Screenshots at 1440/1024/390/360
must be taken and opened, including light/dark, empty, report, settings and mobile detail.

## Tokens

4px base spacing: 4/8/12/16/24/32. Corners 4px. Sans system font for prose,
system monospace for IDs. Body 14/20px, section title 18/24px. No external font fetch.
Light: canvas #F7F5F0, surface #FFFFFF, ink #202522, muted #525A55,
border #C7CBC5, accent #246144. Dark: canvas #171C19, surface #222A25,
ink #F2F3ED, muted #B5BEB6, border #58645B, accent #9CD4AE.
Status labels always include words/icons; verify WCAG AA contrast in implementation.
Focus ring 2px with offset; touch targets at least 44px; respect reduced motion.
No gradients, hero artwork, decorative metrics, sparkle icons or gratuitous badges.

## Reading order / wireframes

Desktop: compact navigation | search/filter + dense issue table | selected evidence.
Table columns: issue/repository, gate, language, fit, difficulty, freshness, blockers.
Sort only supported fields; unknown values say Unknown, never zero.
Inspector tabs: facts, evidence, policy, related work, activity. Evidence includes
source, record/SHA where available, fetch time and coverage. Fit never implies permission.
At 360/390px: navigation collapses, search then issue list; selection opens detail
with Back control and restores focus. At 1024px the inspector may replace list;
at 1440px use adjacent inspector. No horizontal page overflow.

## Component and state inventory

Navigation, labeled search form, filters, sortable table/list, inspector, stage log,
history, connection editor. States: empty, loading, partial, offline, quota exhausted,
invalid credentials, unknown eligibility, consent denied. Announce progress with
aria-live; semantic headings/landmarks, keyboard sorting and visible focus.
Preserve filters/history with server ownership once implemented. Never persist keys
in localStorage/sessionStorage. Do not create controls for unavailable capabilities.

## Minimal settings flow

Read `/providers/status` for metadata. Enter masked key -> PUT `/connections/{provider}`;
Replace uses the same PUT. Test explicitly invokes POST `/connections/{provider}/test`
(metadata only; no inference). Disconnect uses DELETE. All mutation/test requests
require `X-OSS-Agent: local`; arbitrary origins are rejected. A successful catalog
request says catalog reachable, not inference verified or free plan confirmed.
Quota is Unknown unless actually reported. UI credentials last only until restart;
environment credentials can return on restart. Inform user to remove them at source.

Future data-consent toggle defaults off, explains selected public evidence transfer,
provider retention/training terms, and does not imply permission to make paid calls.
Milestone 2 adds `/settings/consent` plus per-run public-data consent; no generic
inference/chat endpoint exists. Model selection must use verified metadata; no
prefilled IDs. Free-only mode cannot be disabled. The UI is still deferred to M3.

Implemented with Next.js App Router/strict TypeScript/Tailwind, a small Radix/shadcn-style
tabs wrapper and functional Lucide icons. Secrets stay server-side; independent reads
share a query cache. Lint, typecheck, keyboard/error/persistence flows and actual
screenshots at 1440/1024/390/360px were verified in Milestone 3. See the verification
report and screenshot inspection index for actual results, scope and limitations.


## Fieldwork final product refinement (0.4)

Navigation is Explore, Profile, Saved, Settings; history is a contextual top-bar
link. Original paper/ink/forest colors, system typography, semantic icons and clear
borders remain. More compact headings, direct GitHub issue/repository links,
concise problem/fit/checked-time metadata, provisional score coverage and effort
confidence prioritize real developer decisions. All-blocked reports say no passing
shortlist. Profile offers normalized tags/proficiency/task/time preferences without
PDF or identity fields. Settings explicitly shows GitHub App not configured and
three independent Model Lab cases, each requiring new confirmation. There is no
fake demo data in production or implied provider/hosting readiness.

Skills actually used: vercel:react-best-practices, verification, env-vars and
routing-middleware (read before nonce proxy). No dedicated frontend-design,
anti-AI-slop, Next.js, accessibility or Playwright skill was installed. Next's bundled
route/cookies/CSP/proxy guides were read. Product anti-slop/accessibility criteria,
React checks, targeted axe and real production Chromium screenshots governed QA.
