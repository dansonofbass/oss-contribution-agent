"""Evidence-weighted, provisional fit. Unknown factors are not negative evidence."""

import re
from typing import Any

from oss_agent.investigation import Assessment, RunInput

EXTENSIONS = {
    "py": "Python",
    "ts": "TypeScript",
    "tsx": "TypeScript",
    "js": "JavaScript",
    "jsx": "JavaScript",
    "go": "Go",
    "rs": "Rust",
    "java": "Java",
    "rb": "Ruby",
}


def mentions(term: str, text: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text, re.IGNORECASE))


def preliminary(issue: dict[str, Any], profile: Any) -> str | None:
    if issue.get("state") != "open":
        return "closed_or_stale"
    if "pull_request" in issue:
        return "pull_request_not_issue"
    if issue.get("assignees"):
        return "currently_assigned"
    text = issue.get("title", "") + " " + (issue.get("body") or "")
    explicit = {
        language for ext, language in EXTENSIONS.items() if re.search(r"\." + ext + r"\b", text)
    }
    user = {s.lower() for s in (profile.languages or [profile.language]) + profile.skills}
    if (
        explicit
        and not any(language.lower() in user for language in explicit)
        and not mentions("documentation", text)
    ):
        return "explicit_task_language_mismatch"
    return None


def score_fit(a: Assessment, issue: dict[str, Any], request: RunInput) -> None:
    p = request.profile
    text = issue.get("title", "") + " " + (issue.get("body") or "")
    text += " " + " ".join(area["path"] for area in a.source_areas)
    explicit_languages = {
        language for ext, language in EXTENSIONS.items() if re.search(r"\." + ext + r"\b", text)
    }
    explicit_languages.update(
        language for language in set(EXTENSIONS.values()) if mentions(language, text)
    )
    groups: list[tuple[str, list[str]]] = [
        ("language", p.languages or [p.language]),
        ("frameworks_tooling", p.frameworks),
        ("task_skills", p.skills),
        ("domain", p.interests),
        ("experience", [p.experience]),
    ]
    factors: list[dict[str, Any]] = []
    for (name, terms), weight in zip(groups, request.fit_weights, strict=True):
        matched = [term for term in terms if mentions(term, text)]
        negative = (
            name == "language"
            and bool(explicit_languages)
            and not any(t.lower() in {l.lower() for l in explicit_languages} for t in terms)
        )
        if name == "experience":
            matched = (
                [p.experience]
                if (
                    p.experience == "experienced"
                    and re.search(r"distributed|concurren|settlement", text, re.IGNORECASE)
                )
                or (
                    p.experience == "newcomer"
                    and re.search(r"first.issue|beginner|docs? typo", text, re.IGNORECASE)
                )
                else []
            )
        status = "positive" if matched else "negative" if negative else "unknown"
        factors.append(
            {
                "factor": name,
                "weight": weight,
                "status": status,
                "matched": matched,
                "evidence_ids": a.evidence_ids[:1] if status != "unknown" else [],
            }
        )
    known = sum(f["weight"] for f in factors if f["status"] != "unknown")
    positive = sum(f["weight"] for f in factors if f["status"] == "positive")
    a.fit_factors = factors
    a.fit_coverage = known / 100
    a.fit_score = round(100 * positive / known, 1) if known >= 25 else None
    a.problem = (issue.get("body") or issue.get("title") or "")[:240]
    a.recommendation = (
        "Choose another issue: " + "; ".join(a.blockers[:2])
        if a.blockers
        else "Complete required actions: " + "; ".join(a.approvals[:2])
        if a.approvals
        else "Review unresolved evidence and verify current state on GitHub"
    )
