# Milestone 3 visual inspection

34 actual Chromium PNGs captured locally on 29 December 2026. `live-*` images
show the persisted public GitHub investigation. `fixture-*` deliberately uses
synthetic data through isolated FastAPI/SQLite. Capture does not imply every image
was manually inspected; representative final images reviewed include:

| Width | Inspected screens | Findings |
| --- | --- | --- |
| 1440 | Real workspace, dark fixture inspector, loading/empty/offline, community, history comparison | Stable list/detail hierarchy; sample denominators visible; no clipping |
| 1024 | Real inspector, fixture workspace and dark connections | Responsive transition; controls remain usable |
| 390 | Real inspector, dark fixture inspector | Full-width detail, policy wrapping, tabs/back fit |
| 360 | Real workspace, fixture profile and full dark connections | Navigation/forms/consent fit without horizontal overflow |

Review corrected text sizing, underlined inline links, mobile focus return,
skip-link visibility and provider-loading capture timing. Final offline instructions
now refer to the configured API origin. Keyboard/overflow/axe assertions ran at all
four widths. No manual screen-reader certification or physical-device test.

- [Actual workspace 1440](live-workspace-light-1440.png)
- [Actual inspector 1024](live-inspector-light-1024.png)
- [Actual inspector 390](live-inspector-light-390.png)
- [Actual workspace 360](live-workspace-light-360.png)
- [Dark inspector 1440](fixture-inspector-dark-1440.png)
- [Dark connections 360](fixture-settings-dark-360.png)
- [Profile 360](fixture-profile-light-360.png)
- [Community](fixture-community-light-1440.png), [policy](fixture-policy-light-1440.png), [evidence](fixture-evidence-light-1440.png)
- [History comparison](fixture-history-comparison-1440.png)
- [Loading](fixture-loading-light-1440.png), [empty](fixture-empty-light-1440.png), [offline](fixture-offline-light-1440.png)

Regenerate fixtures with `npm.cmd run test:e2e`; persisted-report images with
`node scripts/visual-live.mjs` from apps/web. The latter reads the existing report
and creates neither a new investigation nor inference.
