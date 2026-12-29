"""Export the local API schema without loading real credentials or starting workers."""

import json
import tempfile
from pathlib import Path

from oss_agent.api import create_app
from oss_agent.config import Settings


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        config = Settings(
            _env_file=None,
            database_path=Path(directory) / "schema.db",
            github_read_token="",
            groq_api_key="",
            gemini_api_key="",
            openrouter_api_key="",
            allow_paid_models=False,
            github_write_enabled=False,
            allow_online_public_code=False,
        )
        schema = create_app(config).openapi()
    Path("docs/openapi.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
    print(f"Exported API {schema['info']['version']}: {len(schema['paths'])} paths")


if __name__ == "__main__":
    main()
