from pathlib import Path
from typing import Literal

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
    fieldwork_mode: Literal["local", "hosted"] = "local"
    database_url: SecretStr = SecretStr("")
    app_base_url: str = ""
    fieldwork_bridge_secret: SecretStr = SecretStr("")
    session_secret: SecretStr = SecretStr("")
    credential_encryption_key: SecretStr = SecretStr("")
    github_app_enabled: bool = False
    github_app_client_id: str = ""
    github_app_client_secret: SecretStr = SecretStr("")

    def hosted_ready(self) -> bool:
        from urllib.parse import urlparse

        from cryptography.fernet import Fernet

        try:
            Fernet(self.credential_encryption_key.get_secret_value().encode())
        except (ValueError, TypeError):
            return False
        url = urlparse(self.app_base_url)
        secrets = [
            self.fieldwork_bridge_secret.get_secret_value(),
            self.session_secret.get_secret_value(),
            self.credential_encryption_key.get_secret_value(),
        ]
        return bool(
            self.database_url.get_secret_value().startswith(("postgresql://", "postgres://"))
            and url.scheme == "https"
            and url.hostname
            and not url.username
            and url.path in {"", "/"}
            and not url.query
            and not url.fragment
            and all(len(v) >= 32 for v in secrets)
            and len(set(secrets)) == 3
        )

    @model_validator(mode="after")
    def foundation_safety(self) -> "Settings":
        if self.allow_paid_models or self.github_write_enabled:
            raise ValueError("Paid inference and GitHub writes are unavailable")
        return self
