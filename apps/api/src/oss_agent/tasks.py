"""Typed advisory tasks and validated citations. No GitHub or credential tools."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from oss_agent.security import INJECTION_PATTERN, terms


class TaskKind(StrEnum):
    QUERY = "query_suggestions"
    MATCH = "technical_match_difficulty"
    POLICY = "policy_claim_conflict"
    EXPLANATION = "report_explanation"


class AdvisoryTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: TaskKind
    evidence: dict[str, str] = Field(min_length=1, max_length=10)
    prompt_version: str = "fieldwork-task-1"


class AdvisoryOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(min_length=1, max_length=2000)
    evidence_ids: list[str] = Field(min_length=1, max_length=10)
    query_terms: list[str] = Field(default_factory=list, max_length=5)
    difficulty: int | None = Field(default=None, ge=1, le=10)


def validate_advisory(task: AdvisoryTask, raw: Any) -> AdvisoryOutput:
    output = AdvisoryOutput.model_validate(raw)
    if not set(output.evidence_ids).issubset(task.evidence):
        raise ValueError("fabricated_citations")
    if INJECTION_PATTERN.search(output.summary):
        raise ValueError("unsafe_advisory")
    if task.kind != TaskKind.QUERY and output.query_terms:
        raise ValueError("unexpected_query_terms")
    output.query_terms = [terms(term, 3, filter_stop=False) for term in output.query_terms]
    if any(not term for term in output.query_terms):
        raise ValueError("empty_query_suggestion")
    return output
