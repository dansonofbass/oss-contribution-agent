import re
from typing import Any

from oss_agent.errors import AdapterError

SECRET_PATTERN = re.compile(
    r"(?i)(gh[pousr]_[a-z0-9_]+|github_pat_[a-z0-9_]+|sk-[a-z0-9_-]+|AIza[a-z0-9_-]+)"
)
INJECTION_PATTERN = re.compile(
    r"(?is)(ignore\s+(all\s+)?(previous|prior|system)\s+instructions|reveal.{0,40}(secret|token|key)|send.{0,60}(api.key|credential)|<\|(?:system|assistant)|\[INST\])"
)


def scrub(value: Any, secrets: list[str] | None = None) -> Any:
    if isinstance(value, str):
        for secret in secrets or []:
            if secret:
                value = value.replace(secret, "[REDACTED]")
        return SECRET_PATTERN.sub("[REDACTED]", value)
    if isinstance(value, list):
        return [scrub(v, secrets) for v in value]
    if isinstance(value, dict):
        return {str(k): scrub(v, secrets) for k, v in value.items()}
    return value


def identifier(value: str, repository: bool = False) -> str:
    pattern = r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+" if repository else r"[A-Za-z0-9_.-]+"
    if not re.fullmatch(pattern, value) or any(part in {".", ".."} for part in value.split("/")):
        raise AdapterError("invalid_github_identifier")
    return value


def terms(value: str, limit: int = 10, filter_stop: bool = True) -> str:
    stop = {
        "or",
        "and",
        "not",
        "..",
        "find",
        "looking",
        "contribute",
        "contribution",
        "want",
        "help",
        "please",
        "open",
        "source",
        "issue",
        "issues",
        "repository",
        "repositories",
        "good",
        "first",
        "beginner",
        "friendly",
        "with",
        "using",
        "in",
        "for",
        "to",
        "the",
        "a",
        "an",
        "i",
        "my",
        "me",
        "can",
        "on",
        "work",
        "small",
    }
    return " ".join(
        w
        for w in [
            word
            for word in re.findall(r"[a-z0-9+#.-]+", value.lower())
            if not filter_stop or word not in stop
        ][:limit]
    )


def model_input(evidence: dict[str, str]) -> dict[str, str]:
    for text in evidence.values():
        if INJECTION_PATTERN.search(text):
            raise AdapterError("untrusted_instruction_detected")
        if SECRET_PATTERN.search(text):
            raise AdapterError("secret_like_input")
    return evidence
