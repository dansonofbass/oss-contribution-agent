# Provider readiness and dashboard confirmation

Actual checks on 2026-12-29 are recorded in `readiness-results.json`. The initial check
found blank credentials. A later check at 07:43 UTC found all four configured and
confirmed that their values loaded from the local .env. No alternate credential
stores were searched. No real secret was printed or passed through a prompt; this
implementation did not change .env.

The authenticated GitHub public repository GET for `python/cpython` returned HTTP 200,
confirmed public visibility and reported 4,983 primary requests remaining. An earlier
anonymous check also returned 200 (59 remaining). Search has a separate quota.
Groq's authenticated catalog returned 11 entries. Gemini's authenticated catalog
returned 50 entries (a bounded first catalog page, not an exhaustive model list).
OpenRouter's catalog returned 460 entries; 15 free IDs passed the explicit zero-price
guard. Its authenticated `/key` check returned HTTP 200. All values are timestamped
observations, not permanent availability promises. No account billing state was changed.

Exactly one OpenRouter inference request was attempted with `openrouter/free`, a
64-output-token cap, zero token-price ceilings and provider fallbacks disabled.
It returned HTTP 200 and reported 22 prompt tokens, 64 completion tokens, 86 total
tokens and **cost 0**. The visible reply was empty. This confirms an accepted zero-cost
inference response, but not useful visible generation or live structured analysis.
The small cap may have limited visible output; the precise cause is unverified.
No second inference was attempted. Keep `data/readiness-smoke-attempted.json`.
Paid inference and GitHub writes remained false. Groq/Gemini inference was not attempted
because their account free-tier entitlement cannot be established by metadata.

Git exclusion was verified using Git's actual check-ignore rules with a temporary
metadata directory against this working tree; no .env contents were copied. This
workspace has no .git directory and no tracked-file index to audit. After initializing
Git yourself, use `git check-ignore .env` and ensure .env is not tracked. The readiness
script does not initialize or modify this repository.

## After saving keys

Use exact variable names from `.env.example` and save .env in the repository root.
Restart the server. Run `python scripts/readiness.py` in the virtual environment for
metadata only. It validates Groq/Gemini catalogs and OpenRouter's authenticated `/key`
endpoint as well as its public catalog. Do not send credentials in chat. A public
model catalog alone does not establish credential validity.

Explicit `--smoke` permits one 64-output-token OpenRouter call after key and zero-priced
free-model validation. An atomic ledger is created before the request; interruption
does not permit an automatic repeat. The prompt is a generic readiness sentence;
there are zero token-price ceilings, no fallback, tools, purchases or repository data.

## Groq dashboard prerequisites

Select the correct organization/project. Confirm API plan **Free**, a currently
supported model with free-plan limits for your account, no paid billing/auto top-ups,
and acceptable usage/data-retention terms. Review account-specific request/token
limits. A successful catalog or advertised free tier cannot prove billing status.
See [Groq limits](https://console.groq.com/docs/rate-limits) and
[spend limits](https://console.groq.com/docs/spend-limits).

## Gemini dashboard prerequisites

Select the exact AI Studio project behind the key. Confirm usage tier **Free**, the
intended model's free input/output tier in your region/account, and no paid billing
or automatic upgrade. Review free-tier data-use/training terms and project-specific
limits. See [billing tiers](https://ai.google.dev/gemini-api/docs/billing) and
[pricing](https://ai.google.dev/gemini-api/docs/pricing).

Dashboard confirmation is a prerequisite, not implemented entitlement verification.
Groq/Gemini inference stays disabled even after informal confirmation; an arbitrary
model cannot become free through a configuration label. Current eligible AI routing
uses verified OpenRouter free models only.

## Milestone 3 separately approved attempt

The user separately approved exactly one additional structured-output test. It used
live-verified zero-priced `liquid/lfm-3-1.7b:free`, public evidence, at most 1,200
output tokens, no retry and no fallback. HTTP 200 and reported cost 0 did not yield
valid structured analysis; citation accuracy is not measurable. The original smoke
ledger remains unchanged. See [actual result](structured-readiness-results.json)
and [Milestone 3 report](milestone-3-verification.md). This does not authorize
another smoke test or establish Groq/Gemini free-tier entitlement.
