from datetime import date, datetime
from enum import StrEnum
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator


class ProviderName(StrEnum):
    GITHUB = "github"
    GROQ = "groq"
    GEMINI = "gemini"
    OPENROUTER = "openrouter"


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request: str = Field(min_length=1, max_length=500)
    language: str = Field(default="Python", pattern=r"^[A-Za-z0-9+#. -]{1,30}$")
    max_difficulty: int = Field(default=3, ge=1, le=10)
    skills: list[str] = Field(default_factory=list, max_length=20)
    frameworks: list[str] = Field(default_factory=list, max_length=20)
    interests: list[str] = Field(default_factory=list, max_length=20)
    languages: list[str] = Field(default_factory=list, max_length=10)
    organizations: list[str] = Field(default_factory=list, max_length=5)
    repositories: list[str] = Field(default_factory=list, max_length=5)
    preferred_countries: list[str] = Field(default_factory=list, max_length=10)
    licenses: list[str] = Field(default_factory=list, max_length=10)
    labels: list[str] = Field(default_factory=list, max_length=10)
    experience: Literal["newcomer", "intermediate", "experienced"] = "newcomer"
    updated_since: date | None = None
    min_stars: int = Field(default=0, ge=0, le=10_000_000)
    max_stars: int | None = Field(default=None, ge=0, le=10_000_000)
    allow_forks: bool = False
    allow_cla: bool = False
    allow_dco: bool = True
    require_tests: bool = True
    task_types: list[str] = Field(default_factory=list, max_length=8)
    proficiency: dict[str, Literal["beginner", "intermediate", "advanced"]] = Field(
        default_factory=dict, max_length=10
    )
    years_experience: int | None = Field(default=None, ge=0, le=60)
    time_budget_hours: int | None = Field(default=None, ge=1, le=200)
    ai_policy_preference: Literal["manual", "allowed_only", "review"] = "review"

    @field_validator(
        "skills",
        "frameworks",
        "interests",
        "languages",
        "organizations",
        "repositories",
        "preferred_countries",
        "licenses",
        "labels",
        "task_types",
    )
    @classmethod
    def bounded_strings(cls, values: list[str]) -> list[str]:
        if any(
            not value.strip() or len(value) > 120 or any(ord(c) < 32 for c in value)
            for value in values
        ):
            raise ValueError("Profile entries must be nonempty, bounded printable text")
        aliases = {
            "py": "Python",
            "python": "Python",
            "js": "JavaScript",
            "ts": "TypeScript",
            "typescript": "TypeScript",
            "golang": "Go",
            "go": "Go",
            "node": "Node.js",
            "nodejs": "Node.js",
            "reactjs": "React",
            "k8s": "Kubernetes",
            "postgres": "PostgreSQL",
        }
        return list(
            dict.fromkeys(aliases.get(value.strip().lower(), value.strip()) for value in values)
        )


class Evidence(BaseModel):
    id: str
    source_url: str
    fetched_at: datetime
    record_id: int
    coverage: Literal["search-only"] = "search-only"


class Candidate(BaseModel):
    issue_id: int
    title: str
    url: str
    gate: Literal["BLOCKED", "NEEDS_REVIEW"]
    unknowns: list[str]
    evidence: Evidence
    difficulty: int | None = None


class Report(BaseModel):
    schema_version: int = 1
    mode: Literal["no-llm"] = "no-llm"
    candidates: list[Candidate]
    incomplete: bool = True
    caveats: list[str]


class ModelInfo(BaseModel):
    id: str
    structured_output: bool = False
    free_eligible: bool = False
    capabilities: list[str] = Field(default_factory=list)


class Generation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_ids: list[str]
    summary: str = Field(max_length=2000)


class CredentialStore(Protocol):
    def get(self, owner: str, provider: ProviderName) -> SecretStr | None: ...
    def set(self, owner: str, provider: ProviderName, value: SecretStr) -> None: ...
    def delete(self, owner: str, provider: ProviderName) -> None: ...


class ProviderConnection(Protocol):
    async def catalog(self) -> list[ModelInfo]: ...
    async def generate(self, model: str, public_evidence: str) -> Generation: ...


class PublicIssueReader(Protocol):
    async def search(self, profile: Profile) -> tuple[list[Candidate], list[str]]: ...
