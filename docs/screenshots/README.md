# Final Fieldwork visual inspection

27 sanitized Chromium fixture PNGs are published for Fieldwork 0.4. They exercise
real isolated FastAPI/SQLite plus production Next.js, with explicitly SYNTHETIC
GitHub/model transports, never personal keys. Eight historical real-report images
remain locally only; no live investigation was run for this implementation task.

Representative actual screenshots inspected at all requested widths:

| Width | Screens reviewed | Finding |
| --- | --- | --- |
| 1440 | Light inspector, dark inspector, community/policy/evidence, Model Lab | Original compact inventory/detail hierarchy; evidence and actual sample denominators; no fake availability |
| 1024 | Explore results and dark Settings | Direct source actions and readable wrapping; no page horizontal overflow |
| 390 | Dark issue inspector | Mobile back/list flow, four tabs, blockers and provisional coverage fit |
| 360 | Full profile and full dark Settings | Four-item navigation, form constraints/consent, deferred App and Model Lab remain usable |

Corrections after inspection: small fit annotation size, excluded-gate spacing,
legacy duplicate score removal, raw underscore factor labels, optional proficiency
without an invented level, mobile focus, and accurate offline origin instructions.
Advanced evidence/event logs are collapsed by default; desktop inspector intentionally
scrolls internally. Targeted axe/keyboard/overflow checks passed at all widths.
Capture does not mean every image was manually inspected; no physical device,
manual screen-reader or Safari/Firefox certification was performed.

- [Explore 1024](fixture-workspace-light-1024.png)
- [Inspector 1440](fixture-inspector-light-1440.png)
- [Dark inspector 390](fixture-inspector-dark-390.png)
- [Profile 360](fixture-profile-light-360.png)
- [Dark Settings 360](fixture-settings-dark-360.png)
- [Synthetic Model Lab 1440](final-model-lab-1440.png)
- [Evidence](fixture-evidence-light-1440.png), [policy](fixture-policy-light-1440.png), [community](fixture-community-light-1440.png)
- [History comparison](fixture-history-comparison-1440.png)
- [Loading](fixture-loading-light-1440.png), [empty](fixture-empty-light-1440.png), [offline](fixture-offline-light-1440.png)

Reproduce from apps/web: npm.cmd run build, then npm.cmd run test:e2e. Browser
binaries belong under repository-root .playwright in the tested Windows setup.
These tests start isolated API 8001/web 3000, reject occupied ports, and stop only
owned processes. They do not make real GitHub/model outbound calls. See final
verification and deployment guide for local vs simulated vs unexecuted boundaries.
