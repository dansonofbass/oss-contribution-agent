import asyncio

import httpx
from fastapi.testclient import TestClient
from oss_agent.adapters.investigation_github import InvestigationGitHub
from oss_agent.adapters.journal import Journal
from oss_agent.api import OWNER, create_app
from oss_agent.config import Settings
from oss_agent.credentials import MemoryCredentialStore
from oss_agent.domain import Profile
from oss_agent.investigation import RunInput
from oss_agent.workflow import InvestigationEngine

from tests.github_fixture import fixture_handler


def test_unavailable_search_scope_preserves_valid_results_and_coverage(tmp_path):
    async def scenario():
        journal = Journal(tmp_path / "scopes.db")
        run_id = journal.create_run(OWNER, RunInput(profile=Profile(request="fixture")))
        journal.next_run(OWNER)

        def handler(request):
            if request.url.params["q"] == "invalid-scope":
                return httpx.Response(422, json={"message": "Validation Failed"})
            return httpx.Response(
                200, json={"items": [{"id": 1, "private": False}], "incomplete_results": False}
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            github = InvestigationGitHub(client, journal, OWNER, run_id, "", 10, [])
            rows, caveats = await github.search("repositories", ["invalid-scope", "valid-scope"], 1)
        assert len(rows) == 1
        assert "incomplete coverage" in caveats[0]
        assert any(source.coverage == "unavailable" for source in github.sources.values())
        assert all("q=" in source.source_url for source in github.sources.values())

    asyncio.run(scenario())


def test_saved_issues_require_owned_assessments_and_persist(tmp_path):
    config = Settings(_env_file=None, database_path=tmp_path / "saved.db")
    journal = Journal(config.database_path)
    run_id = journal.create_run(
        OWNER, RunInput(profile=Profile(request="Synthetic saved issue"), sample_size=1)
    )
    journal.next_run(OWNER)

    async def seed():
        async with httpx.AsyncClient(transport=httpx.MockTransport(fixture_handler())) as client:
            await InvestigationEngine(
                client, journal, MemoryCredentialStore(), config, OWNER
            ).execute(run_id)

    asyncio.run(seed())
    headers = {"X-OSS-Agent": "local"}
    with TestClient(create_app(config, httpx.MockTransport(fixture_handler()))) as client:
        assert client.put("/saved-issues/101", json={"run_id": run_id}).status_code == 403
        assert (
            client.put("/saved-issues/999", json={"run_id": run_id}, headers=headers).status_code
            == 404
        )
        saved = client.put("/saved-issues/101", json={"run_id": run_id}, headers=headers)
        assert saved.status_code == 200
        assert saved.json()["assessment"]["issue_id"] == 101
        assert client.get(f"/runs/{run_id}").json()["profile"]["request"] == "Synthetic saved issue"
        assert client.get("/runs").json()[0]["profile"]["request"] == "Synthetic saved issue"
    assert not journal.save_issue("another-owner", 101, run_id)
    assert journal.saved_issues("another-owner") == []
    with TestClient(create_app(config)) as client:
        assert len(client.get("/saved-issues").json()) == 1
        assert client.delete("/saved-issues/101", headers=headers).status_code == 200
        assert client.get("/saved-issues").json() == []
    with journal.connect() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
