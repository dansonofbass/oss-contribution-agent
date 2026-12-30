import asyncio
import contextlib
import re
import time
from typing import Any

import httpx

from oss_agent.adapters.investigation_github import InvestigationGitHub
from oss_agent.adapters.journal import Journal
from oss_agent.config import Settings
from oss_agent.domain import CredentialStore, ProviderName
from oss_agent.errors import AdapterError
from oss_agent.intelligence import (
    apply_conflicts,
    community_metrics,
    parse_time,
    policies,
    rank,
    related_pr,
)
from oss_agent.investigation import (
    STAGES,
    Assessment,
    Finding,
    InvestigationReport,
    RunInput,
    Source,
    Stage,
)
from oss_agent.matching import preliminary, score_fit
from oss_agent.queries import plan_queries
from oss_agent.security import identifier, scrub


class InvestigationEngine:
    def __init__(
        self,
        client: httpx.AsyncClient,
        journal: Journal,
        credentials: CredentialStore,
        config: Settings,
        owner: str,
    ) -> None:
        self.client, self.journal, self.credentials, self.config, self.owner = (
            client,
            journal,
            credentials,
            config,
            owner,
        )

    async def execute(
        self, run_id: str, max_units: int | None = None, max_reads: int | None = None
    ) -> None:
        saved = self.journal.run(self.owner, run_id)
        if saved is None or saved["status"] != "running":
            return
        request = RunInput.model_validate(saved["input"])
        state: dict[str, Any] = saved["checkpoint"] or {
            "caveats": [],
            "assessments": [],
            "sources": {},
        }
        secrets = [
            key.get_secret_value()
            for name in ProviderName
            if (key := self.credentials.get(self.owner, name))
        ]
        token = self.credentials.get(self.owner, ProviderName.GITHUB)
        github = InvestigationGitHub(
            self.client,
            self.journal,
            self.owner,
            run_id,
            token.get_secret_value() if token else "",
            request.request_budget,
            secrets,
        )
        github.sources = {k: Source.model_validate(v) for k, v in state.get("sources", {}).items()}
        github.max_reads = max_reads
        try:
            for index in range(saved["stage"], len(STAGES)):
                current = self.journal.run(self.owner, run_id)
                if not current or current["status"] != "running":
                    return
                stage = STAGES[index]
                await self.step(stage, state, request, github, run_id)
                state["sources"] = {k: v.model_dump() for k, v in github.sources.items()}
                report = None
                if stage == Stage.AWAIT_SELECTION:
                    report = InvestigationReport(
                        assessments=[
                            Assessment.model_validate(a)
                            for a in state["assessments"] + state.get("screened_blockers", [])
                        ],
                        repositories=[
                            self.repository_summary(r)
                            for r in state.get("repo_metadata", {}).values()
                        ],
                        evidence=list(github.sources.values()),
                        mode="assisted"
                        if any(
                            a.get("ai", {}).get("status") == "ok"
                            for a in state["assessments"]
                            if a.get("ai")
                        )
                        else "no-llm",
                        caveats=list(
                            dict.fromkeys(
                                state["caveats"]
                                + [
                                    "Search is bounded and cannot establish exhaustive issue availability",
                                    "No coding, claims, legal assent or publication has been performed",
                                    "Scores and difficulty are heuristics, never contribution permission",
                                ]
                            )
                        ),
                        coverage={
                            "search_pages_per_query": request.pages,
                            "candidate_limit": request.candidate_limit,
                            "requests_used": current["requests"],
                            "request_budget": request.request_budget,
                            "window_days": request.window_days,
                            "sample_size": request.sample_size,
                            "evidence_count": len(github.sources),
                            "rejections": state.get("rejections", {}),
                        },
                    )
                self.journal.checkpoint(
                    self.owner,
                    run_id,
                    index,
                    state,
                    stage.value,
                    list(github.sources.values()),
                    report,
                )
                if max_units is not None and index - saved["stage"] + 1 >= max_units:
                    return
        except AdapterError as exc:
            if exc.code == "advance_yield":
                state["sources"] = {k: v.model_dump() for k, v in github.sources.items()}
                with self.journal.connect() as db:
                    self.journal.validate_fence(db)
                    import json

                    db.execute(
                        "UPDATE runs SET checkpoint=? WHERE owner=? AND id=? AND stage=? AND status='running'",
                        (json.dumps(state), self.owner, run_id, index),
                    )
                return
            if exc.code == "checkpoint_interrupted":
                return
            retry_at = None
            if exc.code == "quota_exhausted":
                try:
                    retry_at = time.time() + max(1, int(exc.retry_after or "60"))
                except ValueError:
                    retry_at = time.time() + 60
            self.journal.stop(self.owner, run_id, "paused", exc.code, retry_at)
        except asyncio.CancelledError:
            self.journal.stop(self.owner, run_id, "paused", "process_interrupted")
            raise
        except Exception:  # noqa: BLE001 -- worker boundary deliberately prevents secret-bearing tracebacks
            # Never serialize exception strings: upstream validation can contain secrets.
            self.journal.stop(self.owner, run_id, "failed", "investigation_internal_error")

    async def localize(
        self,
        assessment: Assessment,
        issue: dict[str, Any],
        documents: dict[str, Any],
        github: InvestigationGitHub,
    ) -> None:
        import base64
        from urllib.parse import quote

        text = (issue.get("title") or "") + " " + (issue.get("body") or "")
        paths = list(dict.fromkeys(re.findall(r"(?:[\w.-]+/)+[\w.-]+\.[A-Za-z]+", text)))
        sha = documents.get("sha")
        if not sha:
            return
        for path in paths[:3]:
            if path not in documents.get("tree_paths", []) or any(
                x in path for x in ["..", ":", "%", "\\"]
            ):
                continue
            read = await github.repo_get(
                assessment.repository, "contents/" + quote(path, safe="/"), {"ref": sha}
            )
            if not isinstance(read.value, dict) or read.value.get("size", 999999) > 20000:
                continue
            try:
                content = base64.b64decode(read.value.get("content", ""), validate=False).decode(
                    "utf-8"
                )
                content = str(scrub(content, github.secrets))
            except (ValueError, UnicodeDecodeError):
                continue
            read.source.path = path
            read.source.sha = sha
            read.source.excerpt = content[:4000]
            read.source.excerpt_truncated = len(content) > 4000
            read.source.source_url = f"https://github.com/{assessment.repository}/blob/{sha}/{path}"
            assessment.evidence_ids.append(read.source.id)
            assessment.source_areas.append(
                {"path": path, "sha": sha, "evidence_id": read.source.id}
            )

    @staticmethod
    def repository_summary(repo: dict[str, Any]) -> dict[str, Any]:
        return {
            k: repo.get(k)
            for k in [
                "id",
                "full_name",
                "html_url",
                "language",
                "license",
                "archived",
                "fork",
                "pushed_at",
                "stargazers_count",
            ]
        }

    async def step(
        self,
        stage: Stage,
        state: dict[str, Any],
        request: RunInput,
        github: InvestigationGitHub,
        run_id: str,
    ) -> None:
        profile = request.profile
        if stage == Stage.VALIDATE:
            if profile.time_budget_hours:
                state["caveats"].append(
                    "Time budget is advisory: heuristic effort is not calibrated to hours"
                )
            for name in profile.repositories:
                identifier(name, repository=True)
            for owner in profile.organizations:
                identifier(owner)
            if profile.max_stars is not None and profile.max_stars < profile.min_stars:
                raise AdapterError("invalid_star_range")
            if profile.preferred_countries:
                state["caveats"].append(
                    "Country preferences are advisory: GitHub repository metadata does not establish contributor geography"
                )
        elif stage == Stage.QUERY_PLAN:
            state["queries"] = plan_queries(profile)
            if (
                len(profile.languages)
                * max(1, len(profile.organizations), len(profile.repositories))
                > 4
            ):
                state["caveats"].append("Query plan truncated to four queries per search type")
        elif stage == Stage.REPO_DISCOVERY:
            repos, caveats = await github.search(
                "repositories", state["queries"]["repositories"], request.pages
            )
            state["repo_search"] = [
                r
                for r in repos
                if r.get("private") is False
                and not r.get("archived")
                and (profile.allow_forks or not r.get("fork"))
            ][: request.repository_limit]
            state["caveats"].extend(caveats)
        elif stage == Stage.ISSUE_DISCOVERY:
            if request.recheck_number:
                if len(profile.repositories) != 1:
                    raise AdapterError("recheck_scope_required")
                read = await github.repo_get(
                    profile.repositories[0], f"issues/{request.recheck_number}"
                )
                state["issue_search"] = [read.value] if isinstance(read.value, dict) else []
                return
            queries = list(state["queries"]["issues"])
            # Repository discovery feeds issue discovery, rather than producing unused cards.
            for repo in state.get("repo_search", []):
                name = repo.get("full_name", "")
                identifier(name, repository=True)
                queries.append(f"repo:{name} is:issue is:open is:public")
            issues, caveats = await github.search("issues", queries[:7], request.pages)
            state["issue_search"] = issues
            state["caveats"].extend(caveats)
        elif stage == Stage.FILTER_DEDUP:
            found = {}
            state["screened_blockers"] = []
            rejected: dict[str, int] = {}
            for issue in state["issue_search"]:
                scoped = re.fullmatch(
                    r"https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)", issue.get("html_url", "")
                )
                if (
                    not scoped
                    or (
                        profile.repositories
                        and scoped[1].lower() not in {r.lower() for r in profile.repositories}
                    )
                    or (
                        profile.organizations
                        and scoped[1].split("/")[0].lower()
                        not in {r.lower() for r in profile.organizations}
                    )
                ):
                    rejected["outside_scope_or_unsafe_url"] = (
                        rejected.get("outside_scope_or_unsafe_url", 0) + 1
                    )
                    continue
                rejection = preliminary(issue, profile)
                if rejection:
                    rejected[rejection] = rejected.get(rejection, 0) + 1
                    match = re.fullmatch(
                        r"https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)",
                        issue.get("html_url", ""),
                    )
                    if rejection == "currently_assigned" and match:
                        state["screened_blockers"].append(
                            Assessment(
                                issue_id=issue["id"],
                                repository=match[1],
                                number=int(match[2]),
                                title=issue.get("title", ""),
                                url=issue["html_url"],
                                gate="BLOCKED",
                                blockers=[
                                    "Current assignment; screened before expensive enrichment"
                                ],
                                unknowns=["Search snapshot only; deeper investigation skipped"],
                                evidence_ids=list(github.sources)[:3],
                            ).model_dump()
                        )
                    continue
                match = re.fullmatch(
                    r"https://github\.com/([\w.-]+/[\w.-]+)/issues/(\d+)", issue.get("html_url", "")
                )
                if not match:
                    continue
                name, number = match[1], int(match[2])
                if profile.repositories and name.lower() not in {
                    r.lower() for r in profile.repositories
                }:
                    continue
                if profile.organizations and name.split("/")[0].lower() not in {
                    r.lower() for r in profile.organizations
                }:
                    continue
                found[int(issue["id"])] = {"repository": name, "number": number, "issue": issue}
            state["rejections"] = rejected
            state["targets"] = list(found.values())[: request.candidate_limit]
            if len(found) > request.candidate_limit:
                state["caveats"].append("Candidate enrichment limited by configured bound")
        elif stage == Stage.ENRICH:
            metadata, assessments, enriched = {}, [], []
            for target in state["targets"]:
                name = target["repository"]
                try:
                    repo = await github.repository(name)
                    issue = await github.repo_get(name, f"issues/{target['number']}")
                except AdapterError as exc:
                    if exc.code in {"non_public_repository", "public_visibility_unknown"}:
                        state["caveats"].append(
                            "Skipped repository whose public visibility could not be verified"
                        )
                        continue
                    raise
                if not isinstance(issue.value, dict):
                    state["caveats"].append(
                        "Issue detail unavailable; excluded rather than declared available"
                    )
                    continue
                metadata[name] = repo.value
                assessment = Assessment(
                    issue_id=issue.value["id"],
                    repository=name,
                    number=target["number"],
                    title=issue.value.get("title", ""),
                    url=f"https://github.com/{name}/issues/{target['number']}",
                    evidence_ids=[issue.source.id, repo.source.id],
                    updated_at=issue.value.get("updated_at"),
                    checked_at=issue.source.checked_at,
                    repository_language=repo.value.get("language"),
                    labels=[
                        row["name"]
                        for row in issue.value.get("labels", [])
                        if isinstance(row, dict) and isinstance(row.get("name"), str)
                    ][:30],
                )
                if repo.value.get("archived") or repo.value.get("disabled"):
                    assessment.blockers.append("Repository archived or disabled")
                if repo.value.get("fork") and not profile.allow_forks:
                    assessment.blockers.append("Fork excluded by profile")
                labels = {
                    r.get("name", "").lower()
                    for r in issue.value.get("labels", [])
                    if isinstance(r, dict)
                }
                if profile.labels and not all(label.lower() in labels for label in profile.labels):
                    assessment.blockers.append("Required issue labels not present in fetched issue")
                if profile.updated_since:
                    for field, record in [("updated_at", issue.value), ("pushed_at", repo.value)]:
                        stamp = parse_time(record.get(field))
                        if stamp is None:
                            assessment.unknowns.append(
                                f"Activity filter cannot be verified: {field} missing"
                            )
                        elif stamp.date() < profile.updated_since:
                            assessment.blockers.append(f"Activity outside profile cutoff: {field}")
                license_id = (repo.value.get("license") or {}).get("spdx_id")
                if not license_id or license_id == "NOASSERTION":
                    assessment.unknowns.append("Recognized repository license unavailable")
                elif profile.licenses and license_id not in profile.licenses:
                    assessment.blockers.append("License excluded by profile")
                if repo.value.get("stargazers_count", 0) < profile.min_stars or (
                    profile.max_stars is not None
                    and repo.value.get("stargazers_count", 0) > profile.max_stars
                ):
                    assessment.blockers.append("Repository outside configured star range")
                enriched.append({**target, "issue": issue.value})
                assessments.append(assessment.model_dump())
            state["targets"], state["repo_metadata"], state["assessments"] = (
                enriched,
                metadata,
                assessments,
            )
        elif stage == Stage.POLICY:
            documents, owner_docs = {}, {}
            for name, repo in state["repo_metadata"].items():
                documents[name] = await github.documents(name)
                owner = name.split("/")[0]
                if owner not in owner_docs:
                    owner_docs[owner] = await github.documents(owner + "/.github")
                license_read = await github.repo_get(name, "license")
                documents[name]["license_evidence_id"] = license_read.source.id
                documents[name]["license_read"] = license_read.value is not None
            for row in state["assessments"]:
                a = Assessment.model_validate(row)
                docs = [documents[a.repository], owner_docs[a.repository.split("/")[0]]]
                a.policies, blocked, approvals, unknowns = policies(docs)
                a.blockers.extend(blocked)
                a.approvals.extend(approvals)
                a.unknowns.extend(unknowns)
                if not documents[a.repository]["license_read"]:
                    a.unknowns.append("Actual license file could not be read")
                for doc in docs:
                    a.evidence_ids.extend(doc.get("evidence_ids", []))
                a.evidence_ids.append(documents[a.repository]["license_evidence_id"])
                if not profile.allow_cla and any(
                    p.rule == "cla" and p.status in {"required", "conflicting"} for p in a.policies
                ):
                    a.blockers.append("CLA excluded by profile; no agreement signed")
                if not profile.allow_dco and any(
                    p.rule == "dco" and p.status in {"required", "conflicting"} for p in a.policies
                ):
                    a.blockers.append("DCO excluded by profile; no sign-off performed")
                row.update(a.model_dump())
            state["documents"], state["owner_documents"] = documents, owner_docs
        elif stage == Stage.CONFLICT:
            for row, target in zip(state["assessments"], state["targets"], strict=True):
                a = Assessment.model_validate(row)
                name, number = a.repository, a.number
                comments, comments_complete, ids = await github.sequence(
                    name, f"issues/{number}/comments", request.pages
                )
                for comment in comments:
                    comment.setdefault("_evidence_id", ids[0] if ids else None)
                timeline, timeline_complete, timeline_ids = await github.sequence(
                    name, f"issues/{number}/timeline", request.pages
                )
                related, related_complete, search_ids = await github.related_search(
                    name, number, a.title
                )
                by_number = {int(p["number"]): False for p in related}
                for event in timeline:
                    source_issue = event.get("source", {}).get("issue", {})
                    if not source_issue.get("pull_request"):
                        continue
                    match = re.fullmatch(
                        r"https://github\.com/" + re.escape(name) + r"/pull/(\d+)",
                        source_issue.get("html_url", ""),
                    )
                    if match:
                        by_number[int(match[1])] = True
                    else:
                        related_complete = False
                if len(by_number) > 10:
                    related_complete = False
                prs = []
                for pr_number, linked in list(by_number.items())[:10]:
                    pull = await github.repo_get(name, f"pulls/{pr_number}")
                    ids.append(pull.source.id)
                    if isinstance(pull.value, dict) and "number" in pull.value:
                        prs.append(related_pr(name, number, pull.value, pull.source.id, linked))
                    else:
                        related_complete = False
                a.evidence_ids.extend(ids + timeline_ids + search_ids)
                apply_conflicts(
                    a,
                    target["issue"],
                    comments,
                    prs,
                    comments_complete and timeline_complete and related_complete,
                )
                # Even complete endpoint pages cannot prove absence of unlinked/synonym work.
                a.unknowns.append(
                    "Unlinked competing work and maintainer approval remain unverified"
                )
                row.update(a.model_dump())
        elif stage == Stage.COMMUNITY:
            for name, repo in state["repo_metadata"].items():
                pulls, pc, pids = await github.sequence(
                    name, "pulls", 1, {"state": "all", "sort": "updated", "direction": "desc"}
                )
                issues, ic, iids = await github.sequence(
                    name, "issues", 1, {"state": "all", "sort": "updated", "direction": "desc"}
                )
                pulls, issues = (
                    pulls[: request.sample_size],
                    [i for i in issues if "pull_request" not in i][: request.sample_size],
                )
                # PR list includes merged_at, so these metrics do not require GraphQL.
                comment_sample: dict[int, list[dict[str, Any]] | None] = {}
                for issue in issues:
                    rows, cc, cids = await github.sequence(
                        name, f"issues/{int(issue['number'])}/comments", 1
                    )
                    comment_sample[issue["number"]] = rows if cc else None
                    iids.extend(cids)
                metrics = community_metrics(
                    pulls, issues, comment_sample, request.window_days, pc and ic
                )
                if not pc and not pulls:
                    for metric in [
                        "external_merged",
                        "external_closed_denominator",
                        "stale_open_in_sample",
                        "open_pr_sample_denominator",
                    ]:
                        metrics[metric] = None
                metrics["pr_endpoint_coverage"] = "bounded" if pc else "incomplete"
                metrics["issue_endpoint_coverage"] = "bounded" if ic else "incomplete"
                release = await github.repo_get(name, "releases/latest")
                commit = await github.repo_get(name, "commits", {"per_page": 1})
                checks: Any = None
                check_ids = []
                if isinstance(commit.value, list) and commit.value:
                    sha = commit.value[0].get("sha", "")
                    if re.fullmatch(r"[a-f0-9]{40,64}", sha):
                        read = await github.repo_get(name, f"commits/{sha}/check-runs")
                        checks, check_ids = read.value, [read.source.id]
                recent_checks: list[dict[str, Any]] = []
                for recent_pull in pulls[:3]:
                    sha = recent_pull.get("head", {}).get("sha", "")
                    if re.fullmatch(r"[a-f0-9]{40,64}", sha):
                        read = await github.repo_get(name, f"commits/{sha}/check-runs")
                        check_ids.append(read.source.id)
                        if isinstance(read.value, dict):
                            recent_checks.extend(
                                {**c, "evidence_id": read.source.id}
                                for c in read.value.get("check_runs", [])
                            )
                metrics.update(
                    {
                        "last_push": repo.get("pushed_at"),
                        "last_release": release.value.get("published_at")
                        if isinstance(release.value, dict)
                        else None,
                        "public_ci": [
                            {
                                "name": c.get("name"),
                                "status": c.get("status"),
                                "conclusion": c.get("conclusion"),
                            }
                            for c in checks.get("check_runs", [])
                        ]
                        if isinstance(checks, dict)
                        else None,
                        "health_files_checked": [
                            f["path"] for f in state["documents"][name].get("files", [])
                        ],
                    }
                )
                for row in state["assessments"]:
                    if row["repository"] == name:
                        row["community"] = metrics
                        for ci_check in recent_checks:
                            check_name = ci_check.get("name", "")
                            rule = (
                                "cla"
                                if re.search(r"(?i)(\bcla\b|easycla|cla-assistant)", check_name)
                                else "dco"
                                if re.search(r"(?i)\bdco\b", check_name)
                                else None
                            )
                            if rule:
                                row["policies"].append(
                                    Finding(
                                        rule=rule,
                                        status="required",
                                        detail=f"Observed recent PR check: {check_name}; contributor-specific satisfaction not established",
                                        evidence_ids=[ci_check["evidence_id"]],
                                    ).model_dump()
                                )
                                row["approvals"].append(
                                    f"Observed {rule.upper()} check requires user verification"
                                )
                                if (rule == "cla" and not profile.allow_cla) or (
                                    rule == "dco" and not profile.allow_dco
                                ):
                                    row["blockers"].append(
                                        f"Observed {rule.upper()} check excluded by profile"
                                    )
                        row["evidence_ids"].extend(
                            pids + iids + [release.source.id, commit.source.id] + check_ids
                        )
        elif stage == Stage.RANK:
            for row, target in zip(state["assessments"], state["targets"], strict=True):
                a = Assessment.model_validate(row)
                await self.localize(a, target["issue"], state["documents"][a.repository], github)
                rank(
                    a,
                    target["issue"],
                    state["repo_metadata"][a.repository],
                    state["documents"][a.repository],
                    request,
                )
                score_fit(a, target["issue"], request)
                row.update(a.model_dump())
        elif stage == Stage.OPTIONAL_LLM:
            if not request.use_ai or not request.public_data_consent:
                for a in state["assessments"]:
                    a["ai"] = {
                        "status": "skipped",
                        "reason": "Deterministic fallback; AI not requested",
                    }
                return
            from oss_agent.routing import FreeRouter

            openrouter_key = self.credentials.get(self.owner, ProviderName.OPENROUTER)
            router = FreeRouter(
                self.client,
                self.journal,
                self.owner,
                openrouter_key,
                bool(
                    self.journal.provider_state(self.owner, "consent").get(
                        "allowed",
                        self.config.allow_online_public_code
                        if self.config.fieldwork_mode == "local"
                        else False,
                    )
                ),
                consent_guard=lambda: (
                    bool(
                        self.journal.provider_state(self.owner, "consent").get(
                            "allowed",
                            self.config.allow_online_public_code
                            if self.config.fieldwork_mode == "local"
                            else False,
                        )
                    )
                    and self.credentials.get(self.owner, ProviderName.OPENROUTER) == openrouter_key
                    and (self.journal.run(self.owner, run_id) or {}).get("status") == "running"
                ),
            )
            # One batched interpretation of top candidates, not one expensive call per issue.
            selected: dict[str, str] = {}
            for a in state["assessments"][:3]:
                for evidence_id in a["evidence_ids"][:2]:
                    source = github.sources.get(evidence_id)
                    if source:
                        selected[evidence_id] = source.excerpt[:900]
                for policy in a["policies"]:
                    for evidence_id in policy["evidence_ids"][:1]:
                        source = github.sources.get(evidence_id)
                        if source and len(selected) < 8:
                            selected[evidence_id] = source.excerpt[:500]
            result = (
                await router.analyze(
                    run_id,
                    request,
                    selected,
                    {
                        "observed_fit_coverage": [
                            a.get("fit_coverage", 0) for a in state["assessments"][:3]
                        ],
                        "gates": [
                            {"issue_id": a["issue_id"], "gate": a["gate"]}
                            for a in state["assessments"][:3]
                        ],
                    },
                )
                if selected
                else {"status": "skipped", "reason": "No evidence selected"}
            )
            for index, a in enumerate(state["assessments"]):
                a["ai"] = (
                    {**result, "scope": "shared top-candidate batch"}
                    if index < 3
                    else {"status": "skipped", "reason": "Outside bounded AI batch"}
                )
            if result["status"] != "ok":
                state["caveats"].append("Optional AI: " + result["reason"])
        elif stage == Stage.REPORT:
            state["assessments"].sort(
                key=lambda a: (
                    {"CANDIDATE": 0, "NEEDS_APPROVAL": 1, "NEEDS_REVIEW": 2, "BLOCKED": 3}[
                        a["gate"]
                    ],
                    -((a.get("fit_score") or 0) * a.get("fit_coverage", 0)),
                    -(a["heuristic_score"] or 0),
                    a["issue_id"],
                )
            )
            for a in state["assessments"]:
                a["evidence_ids"] = list(dict.fromkeys(a["evidence_ids"]))


class Worker:
    def __init__(self, engine: InvestigationEngine) -> None:
        self.engine = engine
        self.task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self.engine.journal.recover(self.engine.owner)
        self.task = asyncio.create_task(self.loop())

    async def loop(self) -> None:
        while True:
            run_id = self.engine.journal.next_run(self.engine.owner)
            if run_id:
                await self.engine.execute(run_id)
            else:
                await asyncio.sleep(0.1)

    async def close(self) -> None:
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
