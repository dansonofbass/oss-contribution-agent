import asyncio
import base64
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from oss_agent.adapters.investigation_github import InvestigationGitHub
from oss_agent.adapters.journal import Journal
from oss_agent.adapters.providers import zero_priced
from oss_agent.api import create_app
from oss_agent.config import Settings
from oss_agent.credentials import MemoryCredentialStore
from oss_agent.domain import Profile
from oss_agent.errors import AdapterError
from oss_agent.intelligence import community_metrics
from oss_agent.investigation import RunInput
from oss_agent.rate_limits import retry_seconds
from oss_agent.routing import FreeRouter
from oss_agent.workflow import InvestigationEngine
from pydantic import SecretStr

from tests.github_fixture import SHA, fixture_handler

OWNER = "local-installation"


def test_sqlite_connections_are_closed_after_transactions(tmp_path):
    journal = Journal(tmp_path / "handles.db")
    with journal.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        db.execute("SELECT 1")
    journal.path.rename(tmp_path / "closed-handle.db")


def test_observed_pr_cla_checks_require_user_action(tmp_path):
    async def scenario():
        config = Settings(_env_file=None, database_path=tmp_path / "cla-check.db")
        journal = Journal(config.database_path)
        run_id = journal.create_run(
            OWNER, RunInput(profile=Profile(request="fixture", allow_cla=True), sample_size=1)
        )
        journal.next_run(OWNER)
        base = fixture_handler()

        def handler(req):
            if req.url.path.endswith("/pulls"):
                return httpx.Response(
                    200,
                    json=[
                        {
                            "id": 200,
                            "number": 3,
                            "head": {"sha": SHA},
                            "updated_at": datetime.now(UTC).isoformat(),
                        }
                    ],
                )
            if req.url.path.endswith("/check-runs"):
                return httpx.Response(
                    200,
                    json={
                        "check_runs": [
                            {"name": "EasyCLA", "status": "completed", "conclusion": "failure"}
                        ]
                    },
                )
            return base(req)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await InvestigationEngine(
                client, journal, MemoryCredentialStore(), config, OWNER
            ).execute(run_id)
        saved = journal.run(OWNER, run_id)
        assert saved["status"] == "completed"
        assessment = saved["report"]["assessments"][0]
        assert assessment["gate"] == "NEEDS_APPROVAL"
        assert any(f["rule"] == "cla" and f["status"] == "required" for f in assessment["policies"])

    asyncio.run(scenario())


def test_settings_loads_env_without_exposing_synthetic_key(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_READ_TOKEN")
    env = tmp_path / ".env"
    env.write_text("GITHUB_READ_TOKEN=synthetic-env-secret\n", encoding="utf-8")
    settings = Settings(_env_file=env)
    assert settings.github_read_token.get_secret_value() == "synthetic-env-secret"
    assert "synthetic-env-secret" not in repr(settings)


def test_paused_run_resumes_from_checkpoint_after_restart(tmp_path):
    async def scenario():
        config = Settings(_env_file=None, database_path=tmp_path / "resume.db")
        journal = Journal(config.database_path)
        request = RunInput(profile=Profile(request="fixture", allow_cla=True), sample_size=1)
        run_id = journal.create_run(OWNER, request)
        journal.next_run(OWNER)
        stopped = False
        base = fixture_handler()

        async def handler(req):
            nonlocal stopped
            if req.url.path.endswith("/issues/1") and not stopped:
                stopped = True
                journal.control(OWNER, run_id, "cancel")
            return base(req)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            engine = InvestigationEngine(client, journal, MemoryCredentialStore(), config, OWNER)
            await engine.execute(run_id)
        saved = journal.run(OWNER, run_id)
        assert saved["status"] == "cancelled"
        assert saved["stage"] == 5
        journal = Journal(config.database_path)
        journal.control(OWNER, run_id, "resume")
        assert journal.next_run(OWNER) == run_id
        async with httpx.AsyncClient(transport=httpx.MockTransport(base)) as client:
            await InvestigationEngine(
                client, journal, MemoryCredentialStore(), config, OWNER
            ).execute(run_id)
        assert journal.run(OWNER, run_id)["status"] == "completed"
        events = journal.events(OWNER, run_id)
        assert [e.seq for e in events] == list(range(1, len(events) + 1))
        assert sum(e.stage == "VALIDATE" and e.detail == "Stage completed" for e in events) == 1

    asyncio.run(scenario())


def test_safe_policy_links_and_symlink_exclusion(tmp_path):
    async def scenario():
        journal = Journal(tmp_path / "links.db")
        run_id = journal.create_run(OWNER, RunInput(profile=Profile(request="fixture")))
        journal.next_run(OWNER)
        seen = []
        base = fixture_handler()

        def handler(req):
            seen.append(str(req.url))
            if "/git/trees/" in req.url.path:
                return httpx.Response(
                    200,
                    json={
                        "tree": [
                            {
                                "path": "CONTRIBUTING.md",
                                "sha": SHA,
                                "type": "blob",
                                "mode": "100644",
                            },
                            {"path": "docs/rules.md", "sha": SHA, "type": "blob", "mode": "100644"},
                            {"path": "AGENTS.md", "sha": SHA, "type": "blob", "mode": "120000"},
                        ],
                        "truncated": False,
                    },
                )
            if req.url.path.endswith("/contents/CONTRIBUTING.md"):
                text = "[Rules](docs/rules.md) [Forbidden](http://169.254.169.254/cla) [Escape](../../outside.md) [Symlink](AGENTS.md)"
                return httpx.Response(
                    200,
                    json={
                        "content": base64.b64encode(text.encode()).decode(),
                        "encoding": "base64",
                        "type": "file",
                    },
                )
            if req.url.path.endswith("/contents/docs/rules.md"):
                assert req.url.params["ref"] == SHA
                return httpx.Response(
                    200,
                    json={
                        "content": base64.b64encode(b"No AI contributions are accepted.").decode(),
                        "encoding": "base64",
                        "type": "file",
                    },
                )
            return base(req)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            github = InvestigationGitHub(client, journal, OWNER, run_id, "", 50, [])
            doc = await github.documents("fixture/project")
            assert "docs/rules.md" in [f["path"] for f in doc["files"]]
            assert not any(
                "169.254" in url or "outside.md" in url or "/contents/AGENTS.md" in url
                for url in seen
            )

    asyncio.run(scenario())


def test_secret_input_origin_and_stale_checkpoint_security(tmp_path):
    cfg = Settings(_env_file=None, database_path=tmp_path / "security.db")
    with TestClient(create_app(cfg, httpx.MockTransport(fixture_handler()))) as client:
        h = {"X-OSS-Agent": "local"}
        assert (
            client.post(
                "/runs", json={"profile": {"request": "ghp_syntheticnotreal"}}, headers=h
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/runs",
                json={"profile": {"request": "fixture"}},
                headers={**h, "Sec-Fetch-Site": "cross-site"},
            ).status_code
            == 403
        )
        assert (
            client.put(
                "/settings/consent",
                json={"allow_online_public_code": True},
                headers={**h, "Origin": "null"},
            ).status_code
            == 403
        )
    j = Journal(cfg.database_path)
    run_id = j.create_run(OWNER, RunInput(profile=Profile(request="fixture")))
    j.next_run(OWNER)
    j.checkpoint(OWNER, run_id, 0, {}, "VALIDATE", [])
    with pytest.raises(AdapterError):
        j.checkpoint(OWNER, run_id, 0, {"stale": True}, "VALIDATE", [])
    assert len(j.events(OWNER, run_id)) == 2


def test_retry_after_and_unknown_metrics():
    future = format_datetime(datetime.now(UTC) + timedelta(seconds=300))
    assert 299 <= retry_seconds(future) <= 301
    assert retry_seconds("120") == 120
    assert retry_seconds("bad-date") == 60
    metrics = community_metrics([], [], {}, 90, False)
    assert metrics["median_maintainer_proxy_response_hours"] is None
    assert metrics["external_merged_closed_ratio"] is None
    assert metrics["median_merge_wait_days"] is None
    assert metrics["unanswered_in_checked_sample"] is None


@pytest.mark.parametrize(
    "pricing,expected",
    [
        ({"prompt": "0", "completion": "0"}, True),
        ({"prompt": "0.0", "completion": "0.000"}, True),
        ({"prompt": "0", "completion": "0", "request": "0.01"}, False),
        ({"prompt": "0", "completion": "NaN"}, False),
        ({"prompt": "0"}, False),
        ({"prompt": "-1", "completion": "0"}, False),
    ],
)
def test_pricing_fails_closed(pricing, expected):
    assert zero_priced(pricing) is expected


def test_revoked_consent_prevents_inference_after_catalog(tmp_path):
    async def scenario():
        journal = Journal(tmp_path / "consent.db")
        run_id = journal.create_run(OWNER, RunInput(profile=Profile(request="fixture")))
        calls = []

        def handler(req):
            calls.append(req.method)
            assert req.method == "GET"
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "fixture:free",
                            "pricing": {"prompt": "0", "completion": "0"},
                            "supported_parameters": ["structured_outputs"],
                        }
                    ]
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            router = FreeRouter(
                client, journal, OWNER, SecretStr("synthetic"), True, consent_guard=lambda: False
            )
            result = await router.analyze(
                run_id,
                RunInput(profile=Profile(request="fixture"), use_ai=True, public_data_consent=True),
                {"e1": "public data"},
                {},
            )
            assert result["reason"] == "consent_or_connection_revoked"
            assert journal.usage(OWNER, run_id) == []
            assert calls == ["GET"]

    asyncio.run(scenario())


def test_resume_explicit_budget_increase_and_rate_pause(tmp_path):
    j = Journal(tmp_path / "limits.db")
    run_id = j.create_run(OWNER, RunInput(profile=Profile(request="fixture"), request_budget=5))
    j.next_run(OWNER)
    for _ in range(5):
        j.charge_request(OWNER, run_id, 5)
    j.stop(OWNER, run_id, "paused", "request_budget_or_interrupt")
    j.control(OWNER, run_id, "resume", request_budget=10)
    assert j.run(OWNER, run_id)["input"]["request_budget"] == 10
    assert j.run(OWNER, run_id)["requests"] == 5
    j.next_run(OWNER)
    j.stop(OWNER, run_id, "paused", "quota_exhausted", time.time() + 300)
    with pytest.raises(AdapterError, match="invalid_transition_or_retry_not_due"):
        j.control(OWNER, run_id, "resume")
