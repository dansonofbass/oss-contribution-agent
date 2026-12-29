"""Explicit owner-only Model Lab. Never reads root .env or existing key variable."""

import argparse
import asyncio
import json
import tempfile
from getpass import getpass
from pathlib import Path

import httpx
from oss_agent.adapters.journal import Journal
from oss_agent.model_lab import LabInput, run_lab
from pydantic import SecretStr


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--model",
        required=True,
        help="Select an explicit free model from a freshly verified catalog",
    )
    parser.add_argument(
        "--case", choices=["visible", "assigned_policy", "unknown_policy"], required=True
    )
    parser.add_argument("--confirm-one-free-call", action="store_true", required=True)
    args = parser.parse_args()
    print(
        "Confirm account-side add-ons, top-ups and paid purchasing are disabled. Use a NEW rotated key."
    )
    key = SecretStr(getpass("New OpenRouter key (hidden; not saved): "))

    async def execute() -> None:
        with tempfile.TemporaryDirectory() as directory:
            journal = Journal(Path(directory) / "model-lab.db")
            async with httpx.AsyncClient(
                timeout=45, trust_env=False, follow_redirects=False
            ) as client:
                result = await run_lab(
                    client,
                    journal,
                    "manual-owner",
                    key,
                    LabInput(model=args.model, case=args.case, confirm_one_free_call=True),
                )
            print(json.dumps(result, indent=2))

    asyncio.run(execute())


if __name__ == "__main__":
    main()
