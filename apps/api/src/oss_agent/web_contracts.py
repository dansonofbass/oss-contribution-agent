"""Typed read models for the local investigation frontend; secrets are write-only."""

from typing import Any, Literal

from pydantic import BaseModel

from oss_agent.domain import ModelInfo, Profile, ProviderName
from oss_agent.investigation import Assessment


class Identifier(BaseModel):
    id: str


class ProfileEntry(Identifier):
    profile: Profile


class SettingsView(BaseModel):
    allow_online_public_code: bool
    allow_paid_models: Literal[False] = False
    github_write_enabled: Literal[False] = False
    warning: str


class ProviderStatus(BaseModel):
    provider: ProviderName
    connected: bool
    storage: str
    quota: int | None = None
    free_eligibility: str
    health: dict[str, Any]


class ProviderTest(BaseModel):
    status: str
    write_enabled: bool = False
    models: list[ModelInfo] = []
    inference_tested: bool = False


class GitHubIdentity(BaseModel):
    app_configured: bool
    connected: bool
    method: Literal["github_app", "read_key", "anonymous"]
    login: str | None = None
    avatar_url: str | None = None
    verified_at: str | None = None
    expires_at: float | None = None


class RunHistoryEntry(Identifier):
    status: Literal["queued", "running", "completed", "paused", "cancelled", "failed"]
    stage: int
    updated: str
    error: str | None = None
    retry_at: float | None = None
    profile: Profile


class RunView(Identifier):
    status: Literal["queued", "running", "completed", "paused", "cancelled", "failed"]
    stage_index: int
    next_stage: str | None = None
    error: str | None = None
    retry_at: float | None = None
    requests_used: int
    partial_assessments: list[Assessment]
    provider_usage: list[dict[str, Any]]
    profile: Profile


class CreatedRun(Identifier):
    status: Literal["queued"] = "queued"


class SavedIssue(BaseModel):
    run_id: str
    saved_at: str
    assessment: Assessment


class SaveIssueInput(BaseModel):
    run_id: str
