import asyncio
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
from oss_agent.adapters.providers import OnlineProvider
from oss_agent.application import discover
from oss_agent.config import Settings
from oss_agent.credentials import MemoryCredentialStore
from oss_agent.domain import Profile, ProviderName
from oss_agent.errors import AdapterError
from oss_agent.investigation import STAGES, TERMINAL, InvestigationReport, RunInput, Source
from oss_agent.security import scrub
from oss_agent.web_contracts import (
    CreatedRun,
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
ORIGINS = {
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "http://127.0.0.1:3000",
    "http://localhost:3000",
}


class ConnectionInput(BaseModel):
    credential: Annotated[SecretStr, Field(min_length=1, max_length=4096)]


def create_app(
    settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    config = settings or Settings()
    credentials = MemoryCredentialStore()
    for provider, key in [
        (ProviderName.GITHUB, config.github_read_token),
        (ProviderName.GROQ, config.groq_api_key),
        (ProviderName.GEMINI, config.gemini_api_key),
        (ProviderName.OPENROUTER, config.openrouter_api_key),
    ]:
        if key.get_secret_value():
            credentials.set(OWNER, provider, key)
    store = Journal(config.database_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(timeout=15, transport=transport, trust_env=False) as client:
            app.state.client = client
            worker = Worker(InvestigationEngine(client, store, credentials, config, OWNER))
            worker.start()
            try:
                yield
            finally:
                await worker.close()

    app = FastAPI(title="OSS Contribution Agent", version="0.3.0", lifespan=lifespan)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @app.middleware("http")
    async def local_boundary(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        origin = request.headers.get("origin")
        if (origin and origin not in ORIGINS) or request.headers.get(
            "sec-fetch-site"
        ) == "cross-site":
            return JSONResponse({"error": "origin_denied"}, status_code=403)
        if (
            request.method in {"POST", "PUT", "DELETE", "PATCH"}
            and request.headers.get("x-oss-agent") != "local"
        ):
            return JSONResponse({"error": "local_header_required"}, status_code=403)
        response: Response = await call_next(request)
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
            status_code=409 if exc.code.startswith("invalid_transition") else 503,
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "milestone": "3", "mode": "local-only"}

    @app.get("/providers/status", response_model=list[ProviderStatus])
    def status() -> list[dict[str, object]]:
        return [
            {
                "provider": p.value,
                "connected": credentials.get(OWNER, p) is not None,
                "storage": "session-memory",
                "quota": None,
                "free_eligibility": "unknown",
                "health": store.provider_state(OWNER, p.value),
            }
            for p in ProviderName
        ]

    @app.put("/connections/{provider}")
    def connect(provider: ProviderName, body: ConnectionInput) -> dict[str, str]:
        credentials.set(OWNER, provider, body.credential)
        store.provider_state(OWNER, provider.value, {})
        return {"status": "configured", "storage": "session-memory"}

    @app.delete("/connections/{provider}")
    def disconnect(provider: ProviderName) -> dict[str, str]:
        credentials.delete(OWNER, provider)
        store.provider_state(OWNER, provider.value, {})
        return {"status": "disconnected"}

    @app.post("/connections/{provider}/test", response_model=ProviderTest)
    async def test_connection(provider: ProviderName) -> dict[str, object]:
        key = credentials.get(OWNER, provider)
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
                OWNER,
                provider.value,
                {"health": exc.code, "auth_disabled": exc.code == "auth_or_permission_denied"},
            )
            raise
        store.provider_state(
            OWNER, provider.value, {"health": "catalog_reachable", "inference_tested": False}
        )
        return {
            "status": "catalog_reachable",
            "models": [m.model_dump() for m in models],
            "inference_tested": False,
        }

    @app.post("/discovery", status_code=201)
    async def discovery(profile: Profile) -> dict[str, object]:
        report = await discover(
            profile, GitHubReader(app.state.client, credentials.get(OWNER, ProviderName.GITHUB))
        )
        report_id = store.save(OWNER, profile, report)
        return {"id": report_id, "report": report.model_dump(mode="json")}

    @app.get("/reports/{report_id}")
    def report(report_id: str) -> dict[str, object]:
        result = store.get(OWNER, report_id)
        if result is None:
            raise HTTPException(404, "report_not_found")
        return result.model_dump(mode="json")

    def safe_input(body: dict[str, object]) -> None:
        secrets = [
            key.get_secret_value() for p in ProviderName if (key := credentials.get(OWNER, p))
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
            "allow_online_public_code": config.allow_online_public_code,
            "allow_paid_models": False,
            "github_write_enabled": False,
            "warning": "Opt-in sends selected public evidence to a third-party provider; retention/training terms vary. No paid fallback.",
        }

    @app.put("/settings/consent", response_model=SettingsView)
    def set_consent(body: ConsentInput) -> dict[str, object]:
        config.allow_online_public_code = body.allow_online_public_code
        return settings_status()

    @app.get("/profiles", response_model=list[ProfileEntry])
    def profiles() -> object:
        return store.profile(OWNER)

    @app.post("/profiles", status_code=201, response_model=Identifier)
    def save_profile(body: Profile) -> dict[str, object]:
        safe_input(body.model_dump(mode="json"))
        return {"id": store.profile(OWNER, body.model_dump(mode="json"))}

    @app.get("/runs", response_model=list[RunHistoryEntry])
    def runs() -> list[dict[str, object]]:
        return store.history(OWNER)

    @app.post("/runs", status_code=202, response_model=CreatedRun)
    def create_run(body: RunInput) -> dict[str, str]:
        safe_input(body.model_dump(mode="json"))
        return {"id": store.create_run(OWNER, body), "status": "queued"}

    def require_run(run_id: str) -> dict[str, Any]:
        saved = store.run(OWNER, run_id)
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
            "provider_usage": store.usage(OWNER, run_id),
            "profile": saved["input"]["profile"],
        }

    def control(run_id: str, action: str) -> dict[str, object]:
        require_run(run_id)
        store.control(OWNER, run_id, action)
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
        store.control(OWNER, run_id, "resume", body.request_budget if body else None)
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
        return [s.model_dump() for s in store.sources(OWNER, run_id, issue_id)]

    @app.get("/saved-issues", response_model=list[SavedIssue])
    def saved_issues() -> list[dict[str, Any]]:
        return store.saved_issues(OWNER)

    @app.put("/saved-issues/{issue_id}", response_model=SavedIssue)
    def save_issue(issue_id: int, body: SaveIssueInput) -> dict[str, Any]:
        require_run(body.run_id)
        if not store.save_issue(OWNER, issue_id, body.run_id):
            raise HTTPException(404, "assessment_not_found")
        return next(
            row for row in store.saved_issues(OWNER) if row["assessment"]["issue_id"] == issue_id
        )

    @app.delete("/saved-issues/{issue_id}")
    def unsave_issue(issue_id: int) -> dict[str, str]:
        store.unsave_issue(OWNER, issue_id)
        return {"status": "removed"}

    @app.get("/runs/{run_id}/events")
    async def run_events(
        run_id: str, request: Request, after: Annotated[int, Query(ge=0)] = 0
    ) -> StreamingResponse:
        require_run(run_id)
        try:
            cursor = max(after, int(request.headers.get("last-event-id", "0")))
            if cursor < 0:
                raise ValueError
        except ValueError:
            raise HTTPException(422, "invalid_event_cursor") from None

        async def stream() -> AsyncIterator[str]:
            nonlocal cursor
            while True:
                events = store.events(OWNER, run_id, cursor)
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
