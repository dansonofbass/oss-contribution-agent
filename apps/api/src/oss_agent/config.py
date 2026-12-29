from pathlib import Path

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    github_read_token: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    openrouter_api_key: SecretStr = SecretStr("")
    allow_paid_models: bool = False
    allow_online_public_code: bool = False
    github_write_enabled: bool = False
    database_path: Path = Path("data/oss-agent.db")

    @model_validator(mode="after")
    def foundation_safety(self) -> "Settings":
        if self.allow_paid_models or self.github_write_enabled:
            raise ValueError("Paid inference and GitHub writes are unavailable")
        return self
