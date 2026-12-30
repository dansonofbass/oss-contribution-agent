"""Hosted semantics simulated on isolated SQLite; real PostgreSQL is separate."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from oss_agent.adapters.journal import Journal
from oss_agent.adapters.postgres import dialect
from oss_agent.api import create_app
from oss_agent.config import Settings
from oss_agent.credentials import MemoryCredentialStore
from oss_agent.domain import Profile, ProviderName
from oss_agent.errors import AdapterError
from oss_agent.github_auth import GitHubAuthorization
from oss_agent.hosted import EncryptedCredentialStore, HostedState
from oss_agent.investigation import RunInput
from oss_agent.model_lab import CASES, LabInput, run_lab
from pydantic import SecretStr

from tests.github_fixture import fixture_handler


def setup(tmp_path):
    journal = Journal(tmp_path / "hosted-simulation.db")
    with journal.connect() as db:
        db.execute(
            "CREATE TABLE hosted_records(kind TEXT,key TEXT,owner TEXT,body TEXT,expires REAL,PRIMARY KEY(kind,key))"
        )
    config = Settings(
        _env_file=None,
        fieldwork_mode="hosted",
        database_url="postgresql://unused/simulation",
        app_base_url="https://fieldwork.example",
        fieldwork_bridge_secret="b" * 40,
        session_secret="s" * 40,
        credential_encryption_key=Fernet.generate_key().decode(),
        github_read_token="owner-must-not-be-used",
        openrouter_api_key="owner-must-not-be-used",
        github_write_enabled=False,
        allow_paid_models=False,
    )
    return journal, config, HostedState(journal, config)


def headers(config, token=None):
    result = {
        "Origin": config.app_base_url,
        "X-Fieldwork-Bridge": config.fieldwork_bridge_secret.get_secret_value(),
    }
    if token:
        result["X-Fieldwork-Session"] = token
    return result


def test_fail_closed_no_db_or_owner_key_fallback(tmp_path):
    config = Settings(
        _env_file=None, fieldwork_mode="hosted", database_path=tmp_path / "must-not-exist.db"
    )
    with TestClient(create_app(config)) as client:
        assert client.get("/health").json()["ready"] is False
        assert client.get("/runs").status_code == 503
    assert not config.database_path.exists()


def test_hosted_sessions_isolation_encryption_and_restart(tmp_path):
    journal, config, state = setup(tmp_path)
    seen = []

    def deny(request):
        seen.append(request)
        raise AssertionError("No external call expected")

    with TestClient(create_app(config, httpx.MockTransport(deny), journal)) as client:
        assert client.get("/runs").status_code == 403
        assert client.get("/runs", headers=headers(config, "forged")).status_code == 401
        one = client.post("/session", headers=headers(config)).json()["token"]
        two = client.post("/session", headers=headers(config)).json()["token"]
        a, b = headers(config, one), headers(config, two)
        run = client.post("/runs", json={"profile": {"request": "Python tests"}}, headers=a).json()[
            "id"
        ]
        assert client.get(f"/runs/{run}", headers=b).status_code == 404
        assert client.post(f"/runs/{run}/cancel", headers=b).status_code == 404
        assert client.get(f"/issues/101/evidence?run_id={run}", headers=b).status_code == 404
        assert client.put("/saved-issues/101", headers=b, json={"run_id": run}).status_code == 404
        assert client.get("/providers/status", headers=a).json()[0]["connected"] is False
        assert (
            client.post("/profiles", headers=a, json={"request": "private profile"}).status_code
            == 201
        )
        assert client.get("/profiles", headers=b).json() == []
        assert (
            client.put(
                "/connections/github", headers=a, json={"credential": "synthetic-guest-read-key"}
            ).status_code
            == 200
        )
        assert "synthetic-guest-read-key" not in client.get("/providers/status", headers=a).text
        assert (
            client.post("/auth/github/start", headers=a).json()["error"]
            == "github_app_not_configured"
        )
        assert (
            client.get("/runs", headers={**a, "Origin": "https://evil.example"}).status_code == 403
        )
    assert not seen
    with TestClient(create_app(config, httpx.MockTransport(deny), journal)) as restarted:
        assert restarted.get(f"/runs/{run}", headers=a).status_code == 200
        assert restarted.get("/providers/status", headers=a).json()[0]["connected"] is True
        with journal.connect() as db:
            raw = " ".join(row[0] for row in db.execute("SELECT body FROM hosted_records"))
        assert "synthetic-guest-read-key" not in raw
        assert restarted.post("/session/logout", headers=a).status_code == 200
        assert restarted.get("/runs", headers=a).status_code == 401
    assert state.resolve(two)


def test_expiry_rotation_credential_delete_and_quota(tmp_path):
    journal, _config, state = setup(tmp_path)
    token, owner = state.session()
    new, same = state.session(token)
    assert same == owner and state.resolve(token) is None and state.resolve(new) == owner
    vault = EncryptedCredentialStore(state)
    vault.set(owner, ProviderName.OPENROUTER, SecretStr("synthetic-secret"))
    assert vault.get(owner, ProviderName.OPENROUTER).get_secret_value() == "synthetic-secret"
    vault.delete(owner, ProviderName.OPENROUTER)
    assert vault.get(owner, ProviderName.OPENROUTER) is None
    state.reserve("test", 1, 60)
    with pytest.raises(AdapterError, match="hosted_quota"):
        state.reserve("test", 1, 60)
    with journal.connect() as db:
        db.execute("UPDATE hosted_records SET expires=0")
    state.cleanup()
    assert state.resolve(new) is None


def test_concurrent_lease_idempotency_and_recovery(tmp_path):
    journal, _config, state = setup(tmp_path)
    run = journal.create_run("a", RunInput(profile=Profile(request="test")))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda k: state.lease("a", run, k), ["a" * 20, "b" * 20]))
    assert sum(bool(r) for r in results) == 1
    with journal.connect() as db:
        db.execute("UPDATE hosted_records SET expires=0 WHERE kind='lease'")
    fresh = state.lease("a", run, "c" * 20)
    assert fresh
    state.release("a", run, results[0] or results[1])
    assert journal.run("a", run)["status"] == "running"
    state.release("a", run, fresh)
    assert journal.run("a", run)["status"] == "queued"
    assert state.lease("a", run, "c" * 20) is None


def test_request_driven_pipeline_across_new_instances(tmp_path):
    journal, config, state = setup(tmp_path)
    token, owner = state.session()
    calls = []
    base = fixture_handler("keyword_pr")

    def handler(req):
        calls.append(req)
        assert req.method == "GET" and "Authorization" not in req.headers
        return base(req)

    auth = headers(config, token)
    with TestClient(create_app(config, httpx.MockTransport(handler), journal)) as client:
        run = client.post(
            "/runs",
            headers=auth,
            json={"profile": {"request": "synthetic parser", "allow_cla": True}, "sample_size": 1},
        ).json()["id"]
    for index in range(50):
        with TestClient(create_app(config, httpx.MockTransport(handler), journal)) as client:
            before = len(calls)
            result = client.post(
                f"/runs/{run}/advance", headers={**auth, "Idempotency-Key": f"step-{index:016d}"}
            )
            assert result.status_code == 200, result.text
            assert len(calls) - before <= 3
            value = result.json()
            if value["status"] == "completed":
                report = client.get(f"/runs/{run}/report", headers=auth).json()
                assert report["assessments"][0]["gate"] == "NEEDS_REVIEW"
                assert client.get(f"/runs/{run}/event-log", headers=auth).json()
                assert client.get(f"/runs/{run}/events", headers=auth).status_code == 409
                assert (
                    client.put("/saved-issues/101", headers=auth, json={"run_id": run}).status_code
                    == 200
                )
                recheck = client.post("/saved-issues/101/recheck", headers=auth)
                assert recheck.status_code == 202
                new = journal.run(owner, recheck.json()["id"])
                assert new["input"]["recheck_number"] == 1
                assert new["input"]["use_ai"] is False
                assert new["input"]["profile"]["repositories"] == ["fixture/project"]
                break
    else:
        pytest.fail("Pipeline did not complete bounded resumable steps")
    assert journal.saved_issues(owner)


@pytest.mark.parametrize("case", list(CASES))
@pytest.mark.parametrize("valid", [True, False])
def test_model_lab_one_call_and_strict_validation(tmp_path, case, valid):
    journal = Journal(tmp_path / "lab.db")
    calls = []

    def handler(req):
        calls.append(req)
        if req.method == "GET":
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "synthetic:free",
                            "pricing": {"prompt": "0", "completion": "0"},
                            "supported_parameters": ["structured_outputs"],
                        }
                    ]
                },
            )
        payload = json.loads(req.content)
        assert payload["provider"]["allow_fallbacks"] is False
        assert payload["plugins"] == []
        text = "MODEL_OK" if case == "visible" else json.dumps(CASES[case]["expected"])
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"finish_reason": "stop", "message": {"content": text if valid else ""}}
                ],
                "usage": {
                    "prompt_tokens": 30,
                    "completion_tokens": 80,
                    "cost": 0,
                    "completion_tokens_details": {"reasoning_tokens": 75},
                },
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await run_lab(
                client,
                journal,
                "a",
                SecretStr("synthetic"),
                LabInput(model="synthetic:free", case=case, confirm_one_free_call=True),
            )
        assert result["status"] == ("PASS" if valid else "FAIL")
        assert sum(r.method == "POST" for r in calls) == 1

    asyncio.run(scenario())


def test_github_auth_disabled_and_web_pkce_state_replay(tmp_path):
    _, config, state = setup(tmp_path)
    config.github_app_enabled = True
    config.github_app_client_id = "synthetic-client"
    config.github_app_client_secret = SecretStr("synthetic-secret")
    credentials = MemoryCredentialStore()
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(
            200,
            json={"access_token": "synthetic-token"}
            if req.method == "POST"
            else {
                "id": 123,
                "login": "fixture",
                "avatar_url": "https://avatars.githubusercontent.com/u/123",
            },
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = GitHubAuthorization(config, client, credentials, state)
            url = service.start("a")
            from urllib.parse import parse_qs, urlparse

            query = parse_qs(urlparse(url).query)
            assert query["code_challenge_method"] == ["S256"]
            assert "secret" not in url and "scope=" not in url
            result = await service.callback("a", "synthetic-code", query["state"][0])
            assert result["status"] == "connected"
            identity = state.journal.provider_state("a", "github_identity")
            assert identity["login"] == "fixture"
            assert identity["avatar_url"] == "https://avatars.githubusercontent.com/u/123"
            assert "synthetic-token" not in str(identity)
            assert state.journal.provider_state("b", "github_identity") == {}
            with pytest.raises(AdapterError, match="replayed"):
                await service.callback("a", "synthetic-code", query["state"][0])
            assert len(calls) == 2
            service.cancel("a")
            assert state.journal.provider_state("a", "github_identity") == {}
            assert credentials.get("a", ProviderName.GITHUB) is None

    asyncio.run(scenario())


def test_postgres_dialect_preserves_upsert_and_placeholders():
    sql = dialect("INSERT OR REPLACE INTO evidence VALUES(?,?,?,?)")
    assert "ON CONFLICT (run_id,id)" in sql and "%s" in sql and "OR REPLACE" not in sql


def test_stale_lease_cannot_commit_or_reserve_read(tmp_path):
    from oss_agent.hosted import active_lease

    journal, _config, state = setup(tmp_path)
    run = journal.create_run("a", RunInput(profile=Profile(request="test")))
    stale = state.lease("a", run, "first-key-00000000")
    with journal.connect() as db:
        db.execute("UPDATE hosted_records SET expires=0 WHERE kind='lease'")
    fresh = state.lease("a", run, "second-key-0000000")
    token = active_lease.set((run, "a", stale))
    try:
        with pytest.raises(AdapterError, match="checkpoint_interrupted"):
            journal.checkpoint("a", run, 0, {}, "VALIDATE", [])
        with pytest.raises(AdapterError, match="checkpoint_interrupted"):
            journal.charge_request("a", run, 10)
    finally:
        active_lease.reset(token)
    assert fresh and journal.run("a", run)["requests"] == 0


def test_device_flow_backoff_denial_and_cancel(tmp_path):
    _journal, config, _ = setup(tmp_path)
    config.fieldwork_mode = "local"
    config.github_app_enabled = True
    config.github_app_client_id = "synthetic-client"
    seen = []

    def handler(req):
        seen.append(req)
        if req.url.path == "/login/device/code":
            return httpx.Response(
                200,
                json={
                    "device_code": "synthetic-device",
                    "user_code": "TEST-ONLY",
                    "verification_uri": "https://github.com/login/device",
                    "expires_in": 600,
                    "interval": 5,
                },
            )
        return httpx.Response(
            200, json={"error": "slow_down" if len(seen) == 2 else "access_denied"}
        )

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = GitHubAuthorization(config, client, MemoryCredentialStore())
            started = await service.device_start("a")
            assert started["interval"] == 5
            with pytest.raises(AdapterError, match="too_early"):
                await service.device_poll("a")
            service.pending["a"][0]["next_poll"] = 0
            expiration = service.pending["a"][1]
            result = await service.device_poll("a")
            assert result["interval"] == 10
            assert service.pending["a"][1] <= expiration
            service.pending["a"][0]["next_poll"] = 0
            with pytest.raises(AdapterError, match="access_denied"):
                await service.device_poll("a")
            assert not service.pending
            await service.device_start("a")
            service.cancel("a")
            with pytest.raises(AdapterError, match="expired"):
                await service.device_poll("a")

    asyncio.run(scenario())


def test_verified_identity_is_private_expires_and_clears_on_key_replacement(tmp_path):
    import time

    journal, config, state = setup(tmp_path)
    config.github_app_enabled = True
    config.github_app_client_id = "synthetic-client"

    def handler(request):
        assert request.method == "GET" and request.url.path == "/user"
        return httpx.Response(
            200,
            json={"id": 42, "login": "synthetic-user", "avatar_url": "https://evil.test/avatar"},
        )

    app = create_app(config, httpx.MockTransport(handler), journal)
    with TestClient(app) as client:
        token = client.post("/session", headers=headers(config)).json()["token"]
        other = client.post("/session", headers=headers(config)).json()["token"]
        a, b = headers(config, token), headers(config, other)
        owner = state.resolve(token)
        asyncio.run(
            app.state.github_auth.accept(
                owner, {"access_token": "synthetic-oauth-token", "expires_in": 3600}
            )
        )
        identity = client.get("/auth/github/status", headers=a)
        assert identity.json()["login"] == "synthetic-user"
        assert identity.json()["avatar_url"] is None
        assert "synthetic-oauth-token" not in identity.text
        assert client.get("/auth/github/status", headers=b).json()["login"] is None
        record = journal.provider_state(owner, "github_identity")
        journal.provider_state(owner, "github_identity", {**record, "expires_at": time.time() - 1})
        assert client.get("/auth/github/status", headers=a).json()["login"] is None
        journal.provider_state(owner, "github_identity", record)
        replacement = client.put(
            "/connections/github", headers=a, json={"credential": "synthetic-replacement-key"}
        )
        assert replacement.json()["storage"] == "encrypted-ttl"
        assert client.get("/auth/github/status", headers=a).json()["method"] == "read_key"
        client.delete("/auth/github/disconnect", headers=a)
        assert client.get("/auth/github/status", headers=a).json()["connected"] is False
