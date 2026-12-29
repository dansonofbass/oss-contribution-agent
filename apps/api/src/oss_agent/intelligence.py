"""Deterministic evidence interpretation. Heuristics never constitute permission."""

import re
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any, cast

from oss_agent.domain import Profile
from oss_agent.investigation import Assessment, Finding, PolicyStatus, RelatedPR, Relation, RunInput
from oss_agent.security import INJECTION_PATTERN

MAINTAINER = {"OWNER", "MEMBER", "COLLABORATOR"}


def parse_time(value: Any) -> datetime | None:
    try:
        result = datetime.fromisoformat(str(value))
        return result if result.tzinfo else result.replace(tzinfo=UTC)
    except ValueError:
        return None


def policies(
    documents: list[dict[str, Any]],
) -> tuple[list[Finding], list[str], list[str], list[str]]:
    findings: list[Finding] = []
    blockers, approvals, unknowns = [], [], []
    observed: dict[str, list[tuple[str, str, str]]] = {}
    patterns = {
        "cla": r"(?i)(\bCLA\b|contributor licen[sc]e agreement|easycla|cla-assistant)",
        "dco": r"(?i)(\bDCO\b|developer certificate of origin|signed-off-by|sign.off.*required)",
        "assignment": r"(?i)(must|required|please|need to|ask).{0,60}(assign|claim.{0,10}issue)|(?:assign|claim).{0,60}(before|first|required)",
        "approval": r"(?i)(must|required|need to|please).{0,60}(approval|permission|discuss.{0,20}before)|(?:approval|permission).{0,50}(required|before)",
        "ai": r"(?i)(\bAI\b|artificial intelligence|LLM|copilot|machine.generated)",
    }
    for document in documents:
        if not document.get("complete"):
            unknowns.append("Policy file enumeration/content coverage incomplete")
        for file in document.get("files", []):
            text, evidence_id = file["text"], file["evidence_id"]
            if INJECTION_PATTERN.search(text):
                unknowns.append(
                    "Untrusted instruction pattern in repository content; excluded from AI"
                )
            for line in text.splitlines():
                for rule, pattern in patterns.items():
                    if not re.search(pattern, line):
                        continue
                    status = "required"
                    if rule == "ai":
                        if not re.search(
                            r"(?i)(contribut|pull.request|patch|submission|generated.code|AI.assist|AI.generated)",
                            line,
                        ) and not re.search(
                            r"(?i)(contributing|agents|ai.policy|governance)", file.get("path", "")
                        ):
                            continue
                        if re.search(
                            r"(?i)(no\s+(?:AI|LLM)|not (?:accept|allow)|prohibit|forbid|bann?ed|do not.{0,40}(AI|LLM)|(?:AI|LLM).{0,60}(not allowed|not accepted|prohibited|banned))",
                            line,
                        ):
                            status = "prohibited"
                        elif re.search(r"(?i)(allow|welcome|accept|permitted)", line):
                            status = "permitted"
                        else:
                            status = "unknown"
                    elif re.search(
                        r"(?i)(not required|no .{0,30}required|optional|do not require|don't require)",
                        line,
                    ):
                        status = "not_found"
                    observed.setdefault(rule, []).append((status, line[:500], evidence_id))
    for rule in ["cla", "dco", "assignment", "approval", "ai"]:
        rows = observed.get(rule, [])
        if not rows:
            findings.append(
                Finding(
                    rule=rule,
                    status="not_found",
                    detail="Not found in checked files; absence does not establish permission",
                )
            )
            continue
        statuses = {row[0] for row in rows}
        if len(statuses) > 1:
            status = "conflicting"
            unknowns.append(f"Conflicting {rule} policy statements require human review")
        else:
            status = rows[0][0]
        findings.append(
            Finding(
                rule=rule,
                status=cast(PolicyStatus, status),
                detail=" | ".join(row[1] for row in rows)[:1500],
                evidence_ids=list(dict.fromkeys(row[2] for row in rows)),
            )
        )
        if rule == "ai" and "prohibited" in statuses:
            blockers.append("Repository prohibits AI-assisted contributions")
        if rule in {"cla", "dco", "assignment", "approval"} and "required" in statuses:
            approvals.append(rule + " required; no legal assent or maintainer approval performed")
        if rule == "ai" and status == "unknown":
            unknowns.append("AI contribution policy requires interpretation")
    if not any("contributing" in f["path"].lower() for d in documents for f in d.get("files", [])):
        unknowns.append("CONTRIBUTING not found in checked repository/owner documents")
    for document in documents:
        for file in document.get("files", []):
            # External policy links are evidence of unchecked requirements, never fetched arbitrarily.
            links = re.findall(r"https?://[^\s)>]+", file["text"])
            if any(
                re.search(r"(?i)(cla|contribut|policy|guideline|legal|dco)", link)
                for link in links
                if link not in document.get("followed_links", [])
            ):
                unknowns.append(
                    "Linked contribution/legal policy requires review; external URLs not followed"
                )
    return findings, blockers, approvals, list(dict.fromkeys(unknowns))


def claims(comments: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    current: dict[str, dict[str, Any]] = {}
    possible, unknowns = [], []
    ordered = sorted(comments, key=lambda c: c.get("created_at", ""))
    for comment in ordered:
        body = comment.get("body") or ""
        actor = comment.get("user", {}).get("login", "unknown")
        maintainer = comment.get("author_association") in MAINTAINER
        released = re.search(
            r"(?i)(no longer working|unclaim|giving up|can't work|cannot work|free to take|available for others|releas.{0,20}claim)",
            body,
        )
        if released:
            if maintainer and re.search(r"(?i)(free to take|available for others|unclaim)", body):
                for row in current.values():
                    row["active"] = False
                    row["release_comment"] = comment.get("id")
            if actor in current:
                current[actor]["active"] = False
                current[actor]["release_comment"] = comment.get("id")
            continue
        if re.search(
            r"(?i)(\bI(?:'m| am|’m) working on (?:this|it)|\bI(?:'ll| will|’ll) (?:take|work on) this|\bI have (?:started|a (?:fix|patch))|\bclaiming this)",
            body,
        ):
            age = parse_time(comment.get("created_at"))
            current[actor] = {
                "actor": actor,
                "comment_id": comment.get("id"),
                "active": True,
                "created_at": comment.get("created_at"),
                "evidence_id": comment.get("_evidence_id"),
                "age_days": (datetime.now(UTC) - age).days if age else None,
            }
        elif re.search(r"(?i)(can I (?:work|take)|would like to work|please assign|may I)", body):
            possible.append(
                f"Contributor interest in comment {comment.get('id')}; not a confirmed claim"
            )
    active = [row for row in current.values() if row["active"]]
    for row in active:
        if row["age_days"] is None or row["age_days"] > 30:
            unknowns.append("Old or undated claim remains unresolved; age alone is not a release")
    return list(current.values()), ["Active contributor claim" for _ in active], possible + unknowns


def related_pr(
    name: str, number: int, pull: dict[str, Any], evidence_id: str, timeline_link: bool = False
) -> RelatedPR:
    text = (pull.get("body") or "") + "\n" + (pull.get("title") or "")
    ref = rf"(?:https://github\.com/{re.escape(name)}/issues/{number}(?!\d)|(?<![\w/]){re.escape(name)}\#{number}(?!\d)|(?<![\w/])\#{number}(?!\d))"
    exact = bool(re.search(ref, text, re.IGNORECASE))
    closing = bool(
        re.search(r"(?i)\b(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+(?:issue\s+)?" + ref, text)
    )
    relation = (
        "closing_reference"
        if closing
        else "exact_reference"
        if exact
        else "timeline_link"
        if timeline_link
        else "keyword_only"
    )
    return RelatedPR(
        number=int(pull["number"]),
        title=pull.get("title", ""),
        url=f"https://github.com/{name}/pull/{int(pull['number'])}",
        state=pull.get("state", "unknown"),
        draft=bool(pull.get("draft")),
        merged=bool(pull.get("merged_at") or pull.get("merged")),
        relation=cast(Relation, relation),
        evidence_ids=[evidence_id],
    )


def apply_conflicts(
    assessment: Assessment,
    issue: dict[str, Any],
    comments: list[dict[str, Any]],
    prs: list[RelatedPR],
    complete: bool,
) -> None:
    if issue.get("state") != "open":
        assessment.blockers.append("Issue is no longer open")
    if issue.get("assignees"):
        assessment.blockers.append("Issue currently assigned")
    assessment.claims, blocked, unclear = claims(comments)
    assessment.blockers.extend(blocked)
    assessment.unknowns.extend(unclear)
    assessment.related_prs = prs
    for pr in prs:
        if pr.relation == "closing_reference" and pr.state == "open":
            assessment.blockers.append(
                f"Competing {'draft ' if pr.draft else ''}PR #{pr.number} explicitly closes this issue"
            )
        elif pr.relation == "closing_reference" and pr.merged:
            assessment.blockers.append(
                f"Merged PR #{pr.number} explicitly resolves this issue; possible duplicate"
            )
        elif pr.relation in {"exact_reference", "timeline_link"}:
            assessment.unknowns.append(f"Related PR #{pr.number} needs scope review ({pr.state})")
    if not complete:
        assessment.unknowns.append("Comments/timeline/related PR coverage incomplete")


def community_metrics(
    pulls: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    comments: dict[int, list[dict[str, Any]] | None],
    window: int,
    complete: bool,
) -> dict[str, Any]:
    cutoff = datetime.now(UTC) - timedelta(days=window)
    recent_prs = [
        p
        for p in pulls
        if (parse_time(p.get("updated_at")) or datetime.min.replace(tzinfo=UTC)) >= cutoff
    ]
    recent_issues = [
        i
        for i in issues
        if "pull_request" not in i
        and (parse_time(i.get("updated_at")) or datetime.min.replace(tzinfo=UTC)) >= cutoff
    ]
    closed_external = [
        p
        for p in recent_prs
        if p.get("state") == "closed"
        and p.get("author_association") not in MAINTAINER
        and p.get("user", {}).get("type") != "Bot"
    ]
    merged = [p for p in closed_external if p.get("merged_at")]
    waits = []
    for p in recent_prs:
        created, finished = parse_time(p.get("created_at")), parse_time(p.get("merged_at"))
        if created and finished and finished >= created:
            waits.append((finished - created).total_seconds() / 86400)
    responses, unanswered, checked, newcomers = [], 0, 0, []
    for issue in recent_issues:
        rows = comments.get(int(issue.get("number", 0)))
        created = parse_time(issue.get("created_at"))
        if rows is None or created is None:
            continue
        checked += 1
        response_times = [
            at
            for row in rows
            if row.get("author_association") in MAINTAINER
            and (at := parse_time(row.get("created_at"))) is not None
            and at >= created
            and row.get("user", {}).get("login") != issue.get("user", {}).get("login")
        ]
        if response_times:
            delay = (min(response_times) - created).total_seconds() / 3600
            responses.append(delay)
            if issue.get("author_association") in {"FIRST_TIMER", "FIRST_TIME_CONTRIBUTOR"}:
                newcomers.append(delay)
        else:
            unanswered += 1
    stale = [
        p
        for p in recent_prs
        if p.get("state") == "open"
        and (parse_time(p.get("updated_at")) or datetime.now(UTC))
        < datetime.now(UTC) - timedelta(days=30)
    ]
    return {
        "window_days": window,
        "sampled_prs": len(recent_prs),
        "sampled_issues": len(recent_issues),
        "response_checked_issues": checked,
        "maintainer_response_samples": len(responses),
        "median_maintainer_proxy_response_hours": median(responses) if responses else None,
        "unanswered_in_checked_sample": unanswered if checked else None,
        "median_merge_wait_days": median(waits) if waits else None,
        "merge_wait_samples": len(waits),
        "external_merged": len(merged),
        "external_closed_denominator": len(closed_external),
        "external_merged_closed_ratio": len(merged) / len(closed_external)
        if closed_external
        else None,
        "stale_open_in_sample": len(stale),
        "open_pr_sample_denominator": sum(p.get("state") == "open" for p in recent_prs),
        "newcomer_response_samples": len(newcomers),
        "median_newcomer_response_hours": median(newcomers) if newcomers else None,
        "last_merge_in_sample": max(
            (p["merged_at"] for p in recent_prs if p.get("merged_at")), default=None
        ),
        "coverage": "bounded" if complete else "incomplete",
        "caveats": [
            "Updated-time bounded sample, not all repository activity",
            "Author association is a maintainer proxy; bot and private activity can differ",
            "Unanswered means no maintainer proxy reply in fetched comments",
        ],
    }


def rank(
    assessment: Assessment,
    issue: dict[str, Any],
    repo: dict[str, Any],
    documents: dict[str, Any],
    request: RunInput,
) -> None:
    profile: Profile = request.profile
    body = issue.get("body") or ""
    text = " ".join([issue.get("title", ""), body])
    skills = list(
        dict.fromkeys(
            profile.skills + profile.frameworks + (profile.languages or [profile.language])
        )
    )
    for skill in skills:
        if re.search(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", text, re.IGNORECASE):
            assessment.skill_matches.append(
                {
                    "skill": skill,
                    "basis": "Explicit issue title/body mention",
                    "evidence_id": assessment.evidence_ids[0],
                }
            )
    fit = 100 * len(assessment.skill_matches) / len(skills) if skills else None
    clarity = min(
        100.0,
        (40 if len(body) > 100 else 0)
        + (30 if re.search(r"(?i)(reproduc|expected|actual|steps)", body) else 0)
        + (30 if re.search(r"(?i)(test|example|traceback|```)", body) else 0),
    )
    response = assessment.community.get("median_maintainer_proxy_response_hours")
    community = max(0.0, 100 - response / 2.4) if response is not None else None
    updated = parse_time(issue.get("updated_at"))
    freshness = (
        max(0.0, 100 - (datetime.now(UTC) - updated).days * 100 / request.window_days)
        if updated
        else None
    )
    assessment.factors = {
        "skill_fit": fit,
        "task_clarity": clarity,
        "community": community,
        "freshness": freshness,
    }
    values = list(assessment.factors.values())
    assessment.heuristic_score = (
        round(sum((v or 0.0) * w / 100 for v, w in zip(values, request.weights, strict=True)), 2)
        if all(v is not None for v in values)
        else None
    )
    paths = re.findall(r"(?:[\w.-]+/)+[\w.-]+\.[A-Za-z]+", text)
    known = [p for p in paths if p in documents.get("tree_paths", [])]
    if known:
        assessment.difficulty = (
            2
            if all(p.lower().endswith((".md", ".rst", ".txt")) for p in known)
            else 4
            if len(set(known)) <= 2
            else 6
        )
        if re.search(r"(?i)(race condition|concurren|security|migration|architecture)", text):
            assessment.difficulty = max(7, assessment.difficulty)
        assessment.difficulty_basis = "Heuristic from issue-referenced paths verified in pinned tree; source/tests not executed"
        assessment.above_difficulty_threshold = assessment.difficulty > profile.max_difficulty
        if assessment.source_areas:
            assessment.difficulty_confidence = "medium"
            if all(
                re.search(r"(?i)(^|/)(tests?|docs?)/|\.(md|rst)$", p["path"])
                for p in assessment.source_areas
            ) and not re.search(r"(?i)(distributed|settlement|concurren|security|migration)", text):
                assessment.difficulty = (
                    2
                    if all(p["path"].endswith((".md", ".rst")) for p in assessment.source_areas)
                    else 3
                )
            assessment.difficulty_basis = "Pinned source excerpts and explicit issue scope; tests not executed; estimate assumes acceptance criteria are complete"
            assessment.above_difficulty_threshold = assessment.difficulty > profile.max_difficulty
        else:
            assessment.difficulty_confidence = "low"
    else:
        assessment.unknowns.append("Difficulty unknown without a verified task location")
    if profile.require_tests and not any(
        re.search(r"(?i)(^|/)(tests?|specs?)(/|\.)", p) for p in documents.get("tree_paths", [])
    ):
        assessment.unknowns.append("Required test location not found in bounded repository tree")
    assessment.unknowns = list(dict.fromkeys(assessment.unknowns))
    assessment.blockers = list(dict.fromkeys(assessment.blockers))
    assessment.approvals = list(dict.fromkeys(assessment.approvals))
    assessment.gate = (
        "BLOCKED"
        if assessment.blockers
        else "NEEDS_APPROVAL"
        if assessment.approvals
        else "NEEDS_REVIEW"
        if assessment.unknowns
        else "CANDIDATE"
    )
