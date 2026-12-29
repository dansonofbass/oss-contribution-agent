import pytest
from oss_agent.domain import Profile
from oss_agent.intelligence import policies, rank
from oss_agent.investigation import Assessment, RunInput
from oss_agent.matching import preliminary, score_fit


def assessment():
    return Assessment(
        issue_id=1,
        repository="fixture/project",
        number=1,
        title="fixture",
        url="https://github.com/fixture/project/issues/1",
        evidence_ids=["e1"],
    )


def test_historical_assessment_does_not_invent_a_fresh_check_timestamp():
    assert assessment().checked_at is None


def test_query_plan_uses_actual_tooling_domain_and_task_preferences():
    from oss_agent.queries import plan_queries

    plan = plan_queries(
        Profile(
            request="Find issues",
            languages=["Python", "Go"],
            frameworks=["FastAPI"],
            interests=["payments"],
            task_types=["tests"],
        )
    )
    assert len(plan["issues"]) <= 4
    text = " ".join(plan["issues"]).lower()
    assert all(term in text for term in ["fastapi", "payments", "tests"])


def test_optional_ai_never_receives_free_form_profile_context(tmp_path, monkeypatch):
    import asyncio
    import json
    from types import SimpleNamespace

    import httpx
    from oss_agent.adapters.journal import Journal
    from oss_agent.config import Settings
    from oss_agent.credentials import MemoryCredentialStore
    from oss_agent.investigation import Source, Stage
    from oss_agent.routing import FreeRouter
    from oss_agent.workflow import InvestigationEngine

    profile = Profile(
        request="fixture", skills=["private profile note"], frameworks=["private framework note"]
    )
    request = RunInput(profile=profile, use_ai=True, public_data_consent=True)
    journal = Journal(tmp_path / "privacy.db")
    run = journal.create_run("a", request)
    journal.next_run("a")
    seen = []

    async def advisory(self, run_id, body, evidence, context):
        assert "private profile" not in json.dumps(context)
        assert "private framework" not in json.dumps(context)
        assert "skills" not in context and "frameworks" not in context
        seen.append(context)
        return {"status": "skipped", "reason": "offline privacy fixture"}

    monkeypatch.setattr(FreeRouter, "analyze", advisory)
    a = assessment()
    a.evidence_ids = ["e1"]
    source = Source(
        id="e1",
        source_url=a.url,
        fetched_at="2026-01-01",
        checked_at="2026-01-01",
        kind="issue",
        coverage="complete",
        excerpt="Public fixture",
    )
    state = {"assessments": [a.model_dump()], "caveats": []}

    async def scenario():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: pytest.fail("No network expected"))
        ) as client:
            engine = InvestigationEngine(
                client,
                journal,
                MemoryCredentialStore(),
                Settings(
                    _env_file=None,
                    database_path=tmp_path / "privacy.db",
                    allow_online_public_code=True,
                ),
                "a",
            )
            await engine.step(
                Stage.OPTIONAL_LLM, state, request, SimpleNamespace(sources={"e1": source}), run
            )

    asyncio.run(scenario())
    assert seen and state["assessments"][0]["gate"] == "NEEDS_REVIEW"


def test_typed_advisory_rejects_fabricated_citations_and_sanitizes_queries():
    from oss_agent.tasks import AdvisoryTask, TaskKind, validate_advisory

    task = AdvisoryTask(kind=TaskKind.QUERY, evidence={"e1": "public fixture"})
    with pytest.raises(ValueError, match="fabricated"):
        validate_advisory(task, {"summary": "fixture", "evidence_ids": ["invented"]})
    result = validate_advisory(
        task,
        {
            "summary": "public query suggestion",
            "evidence_ids": ["e1"],
            "query_terms": ["repo:example/private OR test"],
        },
    )
    assert all(":" not in term for term in result.query_terms)


@pytest.mark.parametrize(
    "text,permission",
    [
        ("This README supports an AI API.", "not_found"),
        ("AI contributions are prohibited.", "prohibited"),
        ("AI generated contributions are allowed.", "permitted"),
    ],
)
def test_ai_mention_is_not_contribution_permission(text, permission):
    findings, _, _, _ = policies(
        [{"complete": True, "files": [{"path": "README.md", "text": text, "evidence_id": "e1"}]}]
    )
    assert next(f for f in findings if f.rule == "ai").status == permission


def test_profile_change_changes_evidence_fit_and_coverage():
    issue = {
        "title": "Fix FastAPI Python tests",
        "body": "Payments fixture fails in tests/test_invoice.py. Add a Pytest regression.",
    }
    backend = Profile(
        request="tests",
        languages=["Python"],
        skills=["Pytest"],
        frameworks=["FastAPI"],
        interests=["payments"],
        experience="experienced",
    )
    frontend = Profile(
        request="tests",
        languages=["TypeScript"],
        skills=["React"],
        frameworks=["React"],
        experience="newcomer",
    )
    a, b = assessment(), assessment()
    score_fit(a, issue, RunInput(profile=backend))
    score_fit(b, issue, RunInput(profile=frontend))
    assert a.fit_score == 100 and a.fit_coverage == 0.85
    assert b.fit_score == 0 and b.fit_coverage == 0.25
    assert preliminary({**issue, "state": "open"}, frontend) == "explicit_task_language_mismatch"


def test_language_alone_and_misleading_labels_are_not_scope():
    a = assessment()
    request = RunInput(profile=Profile(request="test", skills=["Go"], languages=["Go"]))
    issue = {
        "title": "Improve behavior",
        "body": "Missing details",
        "labels": [{"name": "Go good first issue"}],
    }
    score_fit(a, issue, request)
    assert a.fit_score is None and a.fit_coverage == 0
    rank(a, issue, {"language": "Go"}, {"tree_paths": []}, request)
    assert a.difficulty is None


def test_localized_small_test_and_distributed_complexity_differ():
    a = assessment()
    a.source_areas = [{"path": "tests/test_payment.py", "sha": "a" * 40, "evidence_id": "e2"}]
    request = RunInput(profile=Profile(request="test"))
    rank(
        a,
        {
            "title": "Fix Python assertion",
            "body": "Expected tests/test_payment.py to assert an error.",
        },
        {},
        {"tree_paths": ["tests/test_payment.py"]},
        request,
    )
    assert a.difficulty == 3 and a.difficulty_confidence == "medium"
    b = assessment()
    b.source_areas = a.source_areas
    rank(
        b,
        {"title": "Distributed settlement concurrency bug", "body": "tests/test_payment.py"},
        {},
        {"tree_paths": ["tests/test_payment.py"]},
        request,
    )
    assert b.difficulty >= 7


@pytest.mark.parametrize(
    "issue,reason",
    [
        ({"state": "closed"}, "closed_or_stale"),
        ({"state": "open", "pull_request": {}}, "pull_request_not_issue"),
        ({"state": "open", "assignees": [{"login": "fixture"}]}, "currently_assigned"),
    ],
)
def test_cheap_screening_reasons(issue, reason):
    assert preliminary(issue, Profile(request="test")) == reason
