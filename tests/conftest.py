"""Offline tests cannot inherit an installation's real credentials or consent."""

import pytest


@pytest.fixture(autouse=True)
def isolate_credentials(monkeypatch):
    for name in ["GITHUB_READ_TOKEN", "GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"]:
        monkeypatch.setenv(name, "")
    for name in ["ALLOW_PAID_MODELS", "ALLOW_ONLINE_PUBLIC_CODE", "GITHUB_WRITE_ENABLED"]:
        monkeypatch.setenv(name, "false")
