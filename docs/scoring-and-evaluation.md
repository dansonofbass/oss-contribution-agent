# Matching, effort and evaluation

Fit, eligibility, effort and community remain separate. No score expresses chance
of acceptance. Runtime thresholds do not authorize legal assent or issue claims.

Fit rubric (RunInput.fit_weights, nonnegative and sum 100): language 25,
frameworks/tooling 25, task-specific skills 20, domain 15, experience 15.
Only explicit title/body/relevant path evidence establishes a positive match.
Repository primary language and a misleading good-first-issue label are insufficient.
An explicitly different task language is negative evidence; unmentioned frameworks
and domains are unknown, not definite mismatch. Factors expose evidence IDs/status.
At least 25 known applicable weight is required; otherwise score is unknown.
Observed-factor score = positive known weight / known weight * 100, labeled
**provisional**, with coverage = known weight / 100. Rank uses score * coverage so
a low-coverage 100 cannot dominate a more thoroughly supported match. Eligibility
groups precede rank; blocked observations stay visible separately.

Effort is integer 1-10 or unknown, with low/medium/unknown confidence. Verified pinned
paths establish low-confidence localization; bounded actual source/test excerpts
increase confidence. A scoped docs fix is 2, test-only fix 3, small source task 4,
broader task 6; concurrency/security/migration/distributed settlement raises the
estimate to at least 7. These are configurable-code heuristics, not calibrated time
predictions. Assumptions and above-threshold status are explicit. Source is never
cloned/executed. Missing localization stays unknown regardless of labels.

Cheap screening rejects closed/stale, PR masquerading, explicit cross-stack mismatch,
out-of-scope and assigned results before deep enrichment. Rejection counts persist.
Assigned observations retain a blocked search-only record rather than disappearing.
Up to 10 enriched observations is a ceiling, never a fabricated quota. A wholly
blocked result is explicitly shown as no passing shortlist.

Policy: README AI API/library mention is not a contribution policy. Explicit AI
contribution prohibition, current assignment/claim or exact closing draft/open/merged
fix blocks; keyword-only/closed-unmerged relations require review. Owner defaults,
repository policy and conflicting statements are cited conservatively; unresolved
precedence stays review, never model-granted permission. CLA/DCO/approval are actions.

Run `python -m scripts.evaluate` for 25 hand-labeled synthetic workflow cases:
assignment/claims, draft and merged fixes, keyword/closed related PRs, missing or
conflicting/AI policies, CLA/DCO/approval, incomplete coverage, archive/fork and injection.
Additional matching tests cover misleading labels, task/repo language differences,
small localized tests vs distributed logic, unknown fit, and profile changes.
Model Lab mock tests cover correct/invalid/empty structured output. Quota and cache/
lease tests cover exhaustion and resumed partial state. This is regression coverage,
not measured real-world precision/recall.

## Pending real benchmark: 20-30 audited public issues

After owner rotation/consent, sample 20-30 public issues across docs/tests/source,
backend/frontend stacks and different contribution policies. Do not choose only easy
passing cases. Record pinned sources and timestamps, two human labels for gate,
relevance to BOTH the backend/DevOps persona and beginner frontend persona, effort
range/confidence, current claims/PR links, policy coverage and unknowns. Resolve
disagreements explicitly. Then compare observed gates/relevance, false-clears,
coverage and abstention; retain missed/unknown cases. No probability/accuracy or live
benchmark result is claimed now. Existing readiness ledgers must not be rerun as CI.
