"""Isolated SYNTHETIC browser test API. No real credentials or external network."""

import asyncio
import tempfile
from pathlib import Path

import httpx
import uvicorn
from oss_agent.adapters.journal import Journal
from oss_agent.api import OWNER, create_app
from oss_agent.config import Settings
from oss_agent.credentials import MemoryCredentialStore
from oss_agent.domain import Profile
from oss_agent.investigation import RunInput
from oss_agent.workflow import InvestigationEngine

from tests.github_fixture import fixture_handler


async def seed(config: Settings) -> None:
    journal = Journal(config.database_path)
    run_id = journal.create_run(
        OWNER,
        RunInput(profile=Profile(request="Synthetic browser fixture", min_stars=0), sample_size=1),
    )
    journal.next_run(OWNER)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(fixture_handler("draft_closing_pr"))
    ) as client:
        await InvestigationEngine(client, journal, MemoryCredentialStore(), config, OWNER).execute(
            run_id
        )


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        config = Settings(
            _env_file=None,
            database_path=Path(directory) / "browser.db",
            github_read_token="",
            groq_api_key="",
            gemini_api_key="",
            openrouter_api_key="",
            allow_online_public_code=False,
            allow_paid_models=False,
            github_write_enabled=False,
        )
        asyncio.run(seed(config))
        base = fixture_handler("draft_closing_pr")

        async def handler(request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.08)
            if request.url.host != "api.github.com":
                # Metadata fixtures only; an inference POST fails the test boundary.
                assert request.method == "GET"
                if request.url.path.endswith("/models"):
                    return httpx.Response(
                        200,
                        json={
                            "data": [
                                {
                                    "id": "synthetic/model:free",
                                    "pricing": {"prompt": "0", "completion": "0"},
                                    "supported_parameters": ["structured_outputs"],
                                }
                            ]
                        },
                    )
                return httpx.Response(200, json={"data": {}})
            if request.url.path == "/rate_limit":
                return httpx.Response(200, json={"resources": {}})
            return base(request)

        uvicorn.run(
            create_app(config, httpx.MockTransport(handler)),
            host="127.0.0.1",
            port=8001,
            access_log=False,
        )


if __name__ == "__main__":
    main()
