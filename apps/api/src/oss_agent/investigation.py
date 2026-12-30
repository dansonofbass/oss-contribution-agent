"""Versioned investigation contracts; unknown values remain explicit."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from oss_agent.domain import Profile


class Stage(StrEnum):
    VALIDATE = "VALIDATE"
    QUERY_PLAN = "QUERY_PLAN"
    REPO_DISCOVERY = "REPO_DISCOVERY"
    ISSUE_DISCOVERY = "ISSUE_DISCOVERY"
    FILTER_DEDUP = "FILTER_DEDUP"
    ENRICH = "ENRICH"
    POLICY = "POLICY"
    CONFLICT = "CONFLICT"
    COMMUNITY = "COMMUNITY"
    RANK = "RANK"
    OPTIONAL_LLM = "OPTIONAL_LLM"
    REPORT = "REPORT"
    AWAIT_SELECTION = "AWAIT_SELECTION"


STAGES = list(Stage)
TERMINAL = {"completed", "cancelled", "paused", "failed"}


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: Profile
    recheck_number: int | None = Field(default=None, ge=1, le=10000000)
    pages: int = Field(default=1, ge=1, le=3)
    candidate_limit: int = Field(default=10, ge=1, le=10)
    repository_limit: int = Field(default=3, ge=1, le=5)
    request_budget: int = Field(default=180, ge=5, le=500)
    window_days: int = Field(default=90, ge=7, le=365)
    sample_size: int = Field(default=10, ge=1, le=30)
    use_ai: bool = False
    public_data_consent: bool = False
    model: str | None = Field(default=None, max_length=150)
    max_llm_calls: int = Field(default=2, ge=0, le=6)
    weights: tuple[int, int, int, int] = (35, 25, 25, 15)
    fit_weights: tuple[int, int, int, int, int] = (25, 25, 20, 15, 15)

    @model_validator(mode="after")
    def validate_weights(self) -> "RunInput":
        if min(self.weights) < 0 or sum(self.weights) != 100:
            raise ValueError("Weights must be nonnegative and sum to 100")
        if min(self.fit_weights) < 0 or sum(self.fit_weights) != 100:
            raise ValueError("Fit weights must sum to 100")
        return self


Coverage = Literal["complete", "bounded", "missing", "unavailable", "truncated"]
PolicyStatus = Literal["required", "prohibited", "permitted", "conflicting", "not_found", "unknown"]
Relation = Literal["closing_reference", "exact_reference", "timeline_link", "keyword_only"]


class Source(BaseModel):
    id: str
    source_url: str
    fetched_at: str
    checked_at: str
    kind: str
    coverage: Coverage
    record_id: str | None = None
    sha: str | None = None
    path: str | None = None
    excerpt: str = ""
    excerpt_truncated: bool = False
    line_start: int | None = None
    line_end: int | None = None


class Finding(BaseModel):
    rule: str
    status: PolicyStatus
    detail: str
    evidence_ids: list[str] = Field(default_factory=list)


class RelatedPR(BaseModel):
    number: int
    title: str
    url: str
    state: str
    draft: bool = False
    merged: bool = False
    relation: Relation
    evidence_ids: list[str]


class Assessment(BaseModel):
    issue_id: int
    repository: str
    number: int
    title: str
    url: str
    gate: Literal["BLOCKED", "NEEDS_APPROVAL", "NEEDS_REVIEW", "CANDIDATE"] = "NEEDS_REVIEW"
    updated_at: str | None = None
    repository_language: str | None = None
    labels: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    approvals: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    policies: list[Finding] = Field(default_factory=list)
    related_prs: list[RelatedPR] = Field(default_factory=list)
    claims: list[dict[str, Any]] = Field(default_factory=list)
    community: dict[str, Any] = Field(default_factory=dict)
    skill_matches: list[dict[str, str]] = Field(default_factory=list)
    difficulty: int | None = None
    difficulty_basis: str = "Unknown without source/test localization"
    above_difficulty_threshold: bool | None = None
    factors: dict[str, float | None] = Field(default_factory=dict)
    heuristic_score: float | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    ai: dict[str, Any] | None = None
    fit_score: float | None = None
    fit_coverage: float = 0
    fit_factors: list[dict[str, Any]] = Field(default_factory=list)
    difficulty_confidence: Literal["unknown", "low", "medium"] = "unknown"
    source_areas: list[dict[str, str]] = Field(default_factory=list)
    problem: str = ""
    recommendation: str = "Review evidence and current state on GitHub before acting"
    checked_at: str | None = None


class InvestigationReport(BaseModel):
    schema_version: int = 2
    generated_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    mode: Literal["no-llm", "assisted"] = "no-llm"
    assessments: list[Assessment]
    repositories: list[dict[str, Any]]
    evidence: list[Source]
    incomplete: bool = True
    caveats: list[str]
    coverage: dict[str, Any]


class Analysis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(min_length=1, max_length=20)
    caveats: list[str] = Field(max_length=10)
    skill_interpretation: str = Field(max_length=1000)
    difficulty: int | None = Field(default=None, ge=1, le=10)
    query_suggestions: list[str] = Field(default_factory=list, max_length=5)

    @field_validator("query_suggestions")
    @classmethod
    def bounded_query_suggestions(cls, values: list[str]) -> list[str]:
        from oss_agent.security import terms

        if any(len(v) > 80 for v in values):
            raise ValueError("query_suggestion_too_long")
        return [terms(v, 3, filter_stop=False) for v in values if v.strip()]

    @field_validator("summary", "skill_interpretation")
    @classmethod
    def no_controls(cls, value: str) -> str:
        return "".join(c for c in value if c in "\n\t" or ord(c) >= 32)


class Event(BaseModel):
    seq: int
    stage: str
    status: str
    at: str
    detail: str
