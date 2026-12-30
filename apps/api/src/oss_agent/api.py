import asyncio
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field, SecretStr
from starlette.requests import Request
from starlette.responses import Response

from oss_agent.adapters.github import GitHubReader
from oss_agent.adapters.http import request_json
from oss_agent.adapters.journal import Journal
from oss_agent.adapters.postgres import PostgresJournal
from oss_agent.adapters.providers import OnlineProvider
from oss_agent.application import discover
from oss_agent.config import Settings
from oss_agent.credentials import MemoryCredentialStore
from oss_agent.domain import CredentialStore, Profile, ProviderName
from oss_agent.errors import AdapterError
from oss_agent.github_auth import GitHubAuthorization
from oss_agent.hosted import EncryptedCredentialStore, HostedState, active_lease, request_owner
from oss_agent.investigation import STAGES, TERMINAL, Event, InvestigationReport, RunInput, Source
from oss_agent.model_lab import LabInput, run_lab
from oss_agent.security import scrub
from oss_agent.web_contracts import (
    CreatedRun,
    GitHubIdentity,
    Identifier,
    ProfileEntry,
    ProviderStatus,
    ProviderTest,
    RunHistoryEntry,
    RunView,
    SavedIssue,
    SaveIssueInput,
    SettingsView,
)
from oss_agent.workflow import InvestigationEngine, Worker

OWNER = "local-installation"


def owner() -> str:
    return request_owner.get()


ORIGINS = {
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
}


class ConnectionInput(BaseModel):
    credential: Annotated[SecretStr, Field(min_length=1, max_length=4096)]


def create_app(
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    journal: Journal | None = None,
) -> FastAPI:
    config = settings or Settings()
    hosted = config.fieldwork_mode == "hosted"
    if hosted and not config.hosted_ready():
        unavailable = FastAPI(title="Fieldwork unavailable", docs_url=None, redoc_url=None)

        @unavailable.get("/health")
        def unavailable_health() -> dict[str, object]:
            return {"status": "configuration_required", "ready": False, "mode": "hosted"}

        @unavailable.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
        def missing_configuration(path: str) -> JSONResponse:
            return JSONResponse({"error": "hosted_configuration_required"}, status_code=503)

        return unavailable
    store = journal or (
        PostgresJournal(config.database_url.get_secret_value())
        if hosted
        else Journal(config.database_path)
    )
    hosted_state = HostedState(store, config) if hosted else None
    if hosted_state:
        store.budget_guard = hosted_state.budget
    credentials: CredentialStore = (
        EncryptedCredentialStore(hosted_state) if hosted_state else MemoryCredentialStore()
    )
    for provider, key in [
        (ProviderName.GITHUB, config.github_read_token),
        (ProviderName.GROQ, config.groq_api_key),
        (ProviderName.GEMINI, config.gemini_api_key),
        (ProviderName.OPENROUTER, config.openrouter_api_key),
    ]:
        if not hosted and key.get_secret_value():
            credentials.set(owner(), provider, key)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            timeout=6 if hosted else 15, transport=transport, trust_env=False
        ) as client:
            app.state.client = client
            app.state.github_auth = GitHubAuthorization(
                config, client, credentials, hosted_state, store
            )
            worker = Worker(
                InvestigationEngine(client, store, credentials, config, "local-installation")
            )
            if not hosted:
                worker.start()
            try:
                yield
            finally:
                if not hosted:
                    await worker.close()

    app = FastAPI(
        title="OSS Contribution Agent",
        version="0.4.0",
        lifespan=lifespan,
        docs_url=None if hosted else "/docs",
        redoc_url=None if hosted else "/redoc",
        openapi_url=None if hosted else "/openapi.json",
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*"] if hosted else ["127.0.0.1", "localhost", "testserver"],
    )

    @app.middleware("http")
    async def local_boundary(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        origin = request.headers.get("origin")
        token = None
        if hosted_state:
            supplied = request.headers.get("x-fieldwork-bridge", "")
            if request.url.path != "/health" and not secrets.compare_digest(
                supplied, config.fieldwork_bridge_secret.get_secret_value()
            ):
                return JSONResponse({"error": "bridge_required"}, status_code=403)
            if request.url.path != "/health":
                if origin != config.app_base_url.rstrip("/"):
                    return JSONResponse({"error": "origin_denied"}, status_code=403)
                try:
                    hosted_state.reserve("http:global", 300, 60)
                    hosted_state.reserve(
                        "ip:" + request.headers.get("x-fieldwork-client", "unknown"), 60, 60
                    )
                    if request.url.path != "/session":
                        identity = hosted_state.resolve(request.headers.get("x-fieldwork-session"))
                        if identity is None:
                            return JSONResponse({"error": "session_required"}, status_code=401)
                        hosted_state.reserve("http:" + identity, 60, 60)
                        token = request_owner.set(identity)
                except AdapterError:
                    return JSONResponse(
                        {"error": "hosted_quota_exhausted"},
                        status_code=429,
                        headers={"Retry-After": "60"},
                    )
                if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                    data = await request.body()
                    if len(data) > 32768:
                        if token is not None:
                            request_owner.reset(token)
                        return JSONResponse({"error": "request_too_large"}, status_code=413)
        else:
            if (origin and origin not in ORIGINS) or request.headers.get(
                "sec-fetch-site"
            ) == "cross-site":
                return JSONResponse({"error": "origin_denied"}, status_code=403)
            if (
                request.method in {"POST", "PUT", "DELETE", "PATCH"}
                and request.headers.get("x-oss-agent") != "local"
            ):
                return JSONResponse({"error": "local_header_required"}, status_code=403)
        try:
            response: Response = await call_next(request)
        except Exception:  # noqa: BLE001 -- never expose secret-bearing infrastructure errors
            response = JSONResponse({"error": "service_unavailable"}, status_code=503)
        finally:
            if token is not None:
                request_owner.reset(token)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Pydantic errors can include raw input; never echo a submitted credential.
        return JSONResponse({"error": "invalid_request"}, status_code=422)

    @app.exception_handler(AdapterError)
    async def adapter_error(request: Request, exc: AdapterError) -> JSONResponse:
        return JSONResponse(
            {"error": exc.code},
            status_code=429
            if "quota" in exc.code
            else 409
            if exc.code.startswith("invalid_transition")
            else 503,
            headers={
                "Retry-After": exc.retry_after
                if exc.retry_after and exc.retry_after.isdigit()
                else "60"
            }
            if "quota" in exc.code
            else None,
        )

    @app.get("/health")
    def health() -> dict[str, object]:
        if hosted:
            try:
                with store.connect() as db:
                    ready = (
                        db.execute("SELECT version FROM schema_versions WHERE version=1").fetchone()
                        is not None
                    )
                return {
                    "status": "ok" if ready else "migration_required",
                    "ready": ready,
                    "mode": "hosted",
                }
            except Exception:  # noqa: BLE001 -- sanitized readiness, no connection details
                return {"status": "database_unavailable", "ready": False, "mode": "hosted"}
        return {"status": "ok", "milestone": "3", "mode": "local-only"}

    @app.post("/session")
    def guest_session() -> dict[str, str]:
        if not hosted_state:
            raise HTTPException(404, "local_session_not_required")
        hosted_state.cleanup()
        value, _ = hosted_state.session()
        return {"token": value}

    @app.post("/session/logout")
    def logout(request: Request) -> dict[str, str]:
        if hosted_state:
            hosted_state.logout(request.headers.get("x-fieldwork-session", ""), owner())
        return {"status": "disconnected"}

    class AuthCallback(BaseModel):
        code: str = Field(min_length=1, max_length=512)
        state: str = Field(min_length=1, max_length=256)

    @app.get("/auth/github/status", response_model=GitHubIdentity)
    def github_identity() -> dict[str, object]:
        connected = credentials.get(owner(), ProviderName.GITHUB) is not None
        identity = store.provider_state(owner(), "github_identity")
        verified = (
            connected
            and bool(identity.get("login"))
            and identity.get("expires_at", 0) > time.time()
        )
        return {
            "app_configured": bool(config.github_app_enabled and config.github_app_client_id),
            "connected": connected,
            "method": "github_app" if verified else "read_key" if connected else "anonymous",
            "login": identity.get("login") if verified else None,
            "avatar_url": identity.get("avatar_url") if verified else None,
            "verified_at": identity.get("verified_at") if verified else None,
            "expires_at": identity.get("expires_at") if verified else None,
        }

    @app.post("/auth/github/start")
    def github_start() -> dict[str, str]:
        return {"authorization_url": app.state.github_auth.start(owner())}

    @app.post("/auth/github/callback")
    async def github_callback(body: AuthCallback, request: Request) -> dict[str, object]:
        result = await app.state.github_auth.callback(owner(), body.code, body.state)
        if hosted_state:
            value, _ = hosted_state.session(request.headers.get("x-fieldwork-session"))
            result["session_token"] = value
        return dict(result)

    @app.post("/auth/github/device")
    async def device_start() -> dict[str, object]:
        return dict(await app.state.github_auth.device_start(owner()))

    @app.post("/auth/github/device/poll")
    async def device_poll() -> dict[str, object]:
        return dict(await app.state.github_auth.device_poll(owner()))

    @app.delete("/auth/github/disconnect")
    def github_cancel() -> dict[str, str]:
        app.state.github_auth.cancel(owner())
        return {
            "status": "disconnected",
            "revocation": "local credentials removed; revoke grant in GitHub Settings / Applications",
        }

    @app.post("/model-lab/test")
    async def model_lab(body: LabInput) -> dict[str, object]:
        key = credentials.get(owner(), ProviderName.OPENROUTER)
        if key is None:
            raise HTTPException(409, "connection_missing")
        if not store.provider_state(owner(), "consent").get(
            "allowed", config.allow_online_public_code if not hosted else False
        ):
            raise HTTPException(409, "public_data_consent_required")
        return await run_lab(app.state.client, store, owner(), key, body)

    @app.get("/runtime")
    def runtime_settings() -> dict[str, object]:
        return {
            "mode": config.fieldwork_mode,
            "execution": "advance" if hosted else "worker",
            "github_app_configured": bool(
                config.github_app_enabled and config.github_app_client_id
            ),
            "github_write_enabled": False,
        }

    @app.post("/runs/{run_id}/advance", response_model=RunView)
    async def advance(run_id: str, request: Request) -> dict[str, object]:
        require_run(run_id)
        if not hosted_state:
            raise HTTPException(409, "local_worker_enabled")
        key = request.headers.get("idempotency-key", "")
        if not 16 <= len(key) <= 128:
            raise HTTPException(422, "idempotency_key_required")
        lease = hosted_state.lease(owner(), run_id, key)
        if lease:
            fence = active_lease.set((run_id, owner(), lease))
            try:
                async with asyncio.timeout(25):
                    await InvestigationEngine(
                        app.state.client, store, credentials, config, owner()
                    ).execute(run_id, max_units=1, max_reads=3)
            except TimeoutError:
                pass
            finally:
                active_lease.reset(fence)
                hosted_state.release(owner(), run_id, lease)
        return run_status(run_id)

    @app.get("/providers/status", response_model=list[ProviderStatus])
    def status() -> list[dict[str, object]]:
        return [
            {
                "provider": p.value,
                "connected": credentials.get(owner(), p) is not None,
                "storage": "encrypted-ttl" if hosted else "session-memory",
                "quota": None,
                "free_eligibility": "unknown",
                "health": store.provider_state(owner(), p.value),
            }
            for p in ProviderName
        ]

    @app.put("/connections/{provider}")
    def connect(provider: ProviderName, body: ConnectionInput) -> dict[str, str]:
        credentials.set(owner(), provider, body.credential)
        store.provider_state(owner(), provider.value, {})
        if provider == ProviderName.GITHUB:
            store.provider_state(owner(), "github_identity", {})
        return {"status": "configured", "storage": "encrypted-ttl" if hosted else "session-memory"}

    @app.delete("/connections/{provider}")
    def disconnect(provider: ProviderName) -> dict[str, str]:
        credentials.delete(owner(), provider)
        store.provider_state(owner(), provider.value, {})
        if provider == ProviderName.GITHUB:
            store.provider_state(owner(), "github_identity", {})
        return {"status": "disconnected"}

    @app.post("/connections/{provider}/test", response_model=ProviderTest)
    async def test_connection(provider: ProviderName) -> dict[str, object]:
        key = credentials.get(owner(), provider)
        if key is None:
            raise HTTPException(409, "connection_missing")
        if provider == ProviderName.GITHUB:
            await GitHubReader(app.state.client, key).test()
            return {"status": "read_endpoint_reachable", "write_enabled": False}
        try:
            models = await OnlineProvider(provider, key, app.state.client).catalog()
            if provider == ProviderName.OPENROUTER:
                await request_json(
                    app.state.client,
                    "GET",
                    "https://openrouter.ai/api/v1/key",
                    headers={"Authorization": "Bearer " + key.get_secret_value()},
                )
        except AdapterError as exc:
            store.provider_state(
                owner(),
                provider.value,
                {"health": exc.code, "auth_disabled": exc.code == "auth_or_permission_denied"},
            )
            raise
        store.provider_state(
            owner(), provider.value, {"health": "catalog_reachable", "inference_tested": False}
        )
        return {
            "status": "catalog_reachable",
            "models": [m.model_dump() for m in models],
            "inference_tested": False,
        }

    @app.post("/discovery", status_code=201)
    async def discovery(profile: Profile) -> dict[str, object]:
        if hosted:
            raise HTTPException(409, "hosted_runs_required")
        report = await discover(
            profile, GitHubReader(app.state.client, credentials.get(owner(), ProviderName.GITHUB))
        )
        report_id = store.save(owner(), profile, report)
        return {"id": report_id, "report": report.model_dump(mode="json")}

    @app.get("/reports/{report_id}")
    def report(report_id: str) -> dict[str, object]:
        result = store.get(owner(), report_id)
        if result is None:
            raise HTTPException(404, "report_not_found")
        return result.model_dump(mode="json")

    def safe_input(body: dict[str, object]) -> None:
        secrets = [
            key.get_secret_value() for p in ProviderName if (key := credentials.get(owner(), p))
        ]
        if scrub(body, secrets) != body:
            raise HTTPException(422, "secret_like_input")

    class ConsentInput(BaseModel):
        allow_online_public_code: bool

    class ResumeInput(BaseModel):
        request_budget: int | None = Field(default=None, ge=5, le=500)

    @app.get("/settings", response_model=SettingsView)
    def settings_status() -> dict[str, object]:
        return {
            "allow_online_public_code": bool(
                store.provider_state(owner(), "consent").get(
                    "allowed", config.allow_online_public_code if not hosted else False
                )
            ),
            "allow_paid_models": False,
            "github_write_enabled": False,
            "warning": "Opt-in sends selected public evidence to a third-party provider; retention/training terms vary. No paid fallback.",
        }

    @app.put("/settings/consent", response_model=SettingsView)
    def set_consent(body: ConsentInput) -> dict[str, object]:
        store.provider_state(owner(), "consent", {"allowed": body.allow_online_public_code})
        if not hosted:
            config.allow_online_public_code = body.allow_online_public_code
        return settings_status()

    @app.get("/profiles", response_model=list[ProfileEntry])
    def profiles() -> object:
        return store.profile(owner())

    @app.post("/profiles", status_code=201, response_model=Identifier)
    def save_profile(body: Profile) -> dict[str, object]:
        safe_input(body.model_dump(mode="json"))
        return {"id": store.profile(owner(), body.model_dump(mode="json"))}

    @app.get("/runs", response_model=list[RunHistoryEntry])
    def runs() -> list[dict[str, object]]:
        return store.history(owner())

    @app.post("/runs", status_code=202, response_model=CreatedRun)
    def create_run(body: RunInput) -> dict[str, str]:
        safe_input(body.model_dump(mode="json"))
        if hosted_state:
            hosted_state.reserve("runs:" + owner(), 5, 3600)
            hosted_state.reserve("runs:global", 50, 86400)
            if (
                body.request_budget > 180
                or body.candidate_limit > 10
                or body.pages > 1
                or body.sample_size > 10
            ):
                raise HTTPException(422, "hosted_budget_limit")
        return {"id": store.create_run(owner(), body), "status": "queued"}

    def require_run(run_id: str) -> dict[str, Any]:
        saved = store.run(owner(), run_id)
        if saved is None:
            raise HTTPException(404, "run_not_found")
        return saved

    @app.get("/runs/{run_id}", response_model=RunView)
    def run_status(run_id: str) -> dict[str, object]:
        saved = require_run(run_id)
        return {
            "id": run_id,
            "status": saved["status"],
            "stage_index": saved["stage"],
            "next_stage": STAGES[saved["stage"]].value if saved["stage"] < len(STAGES) else None,
            "error": saved["error"],
            "retry_at": saved["retry_at"],
            "requests_used": saved["requests"],
            "partial_assessments": (saved["checkpoint"] or {}).get("assessments", []),
            "provider_usage": store.usage(owner(), run_id),
            "profile": saved["input"]["profile"],
        }

    def control(run_id: str, action: str) -> dict[str, object]:
        require_run(run_id)
        store.control(owner(), run_id, action)
        return run_status(run_id)

    @app.post("/runs/{run_id}/cancel", response_model=RunView)
    def cancel_run(run_id: str) -> dict[str, object]:
        return control(run_id, "cancel")

    @app.post("/runs/{run_id}/pause", response_model=RunView)
    def pause_run(run_id: str) -> dict[str, object]:
        return control(run_id, "pause")

    @app.post("/runs/{run_id}/resume", response_model=RunView)
    def resume_run(run_id: str, body: ResumeInput | None = None) -> dict[str, object]:
        require_run(run_id)
        if hosted and body and body.request_budget and body.request_budget > 180:
            raise HTTPException(422, "hosted_budget_limit")
        store.control(owner(), run_id, "resume", body.request_budget if body else None)
        return run_status(run_id)

    @app.get("/runs/{run_id}/report", response_model=InvestigationReport)
    def investigation_report(run_id: str) -> InvestigationReport:
        saved = require_run(run_id)
        if saved["report"] is None:
            raise HTTPException(409, "report_not_ready")
        return InvestigationReport.model_validate(saved["report"])

    @app.get("/issues/{issue_id}/evidence", response_model=list[Source])
    def issue_evidence(issue_id: int, run_id: str) -> list[dict[str, object]]:
        require_run(run_id)
        return [s.model_dump() for s in store.sources(owner(), run_id, issue_id)]

    @app.get("/saved-issues", response_model=list[SavedIssue])
    def saved_issues() -> list[dict[str, Any]]:
        return store.saved_issues(owner())

    @app.put("/saved-issues/{issue_id}", response_model=SavedIssue)
    def save_issue(issue_id: int, body: SaveIssueInput) -> dict[str, Any]:
        require_run(body.run_id)
        if not store.save_issue(owner(), issue_id, body.run_id):
            raise HTTPException(404, "assessment_not_found")
        return next(
            row for row in store.saved_issues(owner()) if row["assessment"]["issue_id"] == issue_id
        )

    @app.post("/saved-issues/{issue_id}/recheck", response_model=CreatedRun, status_code=202)
    def recheck_saved(issue_id: int) -> dict[str, str]:
        saved = next(
            (s for s in store.saved_issues(owner()) if s["assessment"]["issue_id"] == issue_id),
            None,
        )
        if not saved:
            raise HTTPException(404, "saved_issue_not_found")
        if hosted_state:
            hosted_state.reserve("runs:" + owner(), 5, 3600)
            hosted_state.reserve("runs:global", 50, 86400)
        a = saved["assessment"]
        previous = store.run(owner(), saved["run_id"])
        if previous is None:
            raise HTTPException(404, "run_not_found")
        profile = Profile.model_validate(previous["input"]["profile"])
        profile.repositories = [a["repository"]]
        profile.organizations = []
        body = RunInput(
            profile=profile,
            recheck_number=a["number"],
            candidate_limit=1,
            sample_size=1,
            request_budget=100,
        )
        return {"id": store.create_run(owner(), body), "status": "queued"}

    @app.delete("/saved-issues/{issue_id}")
    def unsave_issue(issue_id: int) -> dict[str, str]:
        store.unsave_issue(owner(), issue_id)
        return {"status": "removed"}

    @app.get("/runs/{run_id}/event-log", response_model=list[Event])
    def event_log(run_id: str, after: Annotated[int, Query(ge=0)] = 0) -> list[Event]:
        require_run(run_id)
        return store.events(owner(), run_id, after)

    @app.get("/runs/{run_id}/events")
    async def run_events(
        run_id: str, request: Request, after: Annotated[int, Query(ge=0)] = 0
    ) -> StreamingResponse:
        require_run(run_id)
        if hosted:
            raise HTTPException(409, "hosted_polling_required")
        try:
            cursor = max(after, int(request.headers.get("last-event-id", "0")))
            if cursor < 0:
                raise ValueError
        except ValueError:
            raise HTTPException(422, "invalid_event_cursor") from None

        async def stream() -> AsyncIterator[str]:
            nonlocal cursor
            while True:
                events = store.events(owner(), run_id, cursor)
                for event in events:
                    cursor = event.seq
                    yield f"id: {event.seq}\nevent: progress\ndata: {event.model_dump_json()}\n\n"
                saved = require_run(run_id)
                if saved["status"] in TERMINAL:
                    break
                if await request.is_disconnected():
                    break
                if not events:
                    yield ": heartbeat\n\n"
                await asyncio.sleep(0.25)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    return app
