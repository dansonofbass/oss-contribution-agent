"""Offline synthetic regression evaluation; not a real-world performance benchmark."""

import asyncio
import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import httpx
from oss_agent.adapters.journal import Journal
from oss_agent.config import Settings
from oss_agent.credentials import MemoryCredentialStore
from oss_agent.domain import Profile
from oss_agent.investigation import RunInput
from oss_agent.workflow import InvestigationEngine

from tests.github_fixture import fixture_handler


async def main() -> None:
    cases = json.loads(Path("tests/fixtures/discovery_cases.json").read_text())
    observed = []
    with tempfile.TemporaryDirectory() as temp:
        for case in cases:
            config = Settings(
                _env_file=None,
                database_path=Path(temp) / (case["name"] + ".db"),
                allow_paid_models=False,
                github_write_enabled=False,
                allow_online_public_code=False,
            )
            journal = Journal(config.database_path)
            run_id = journal.create_run(
                "evaluation",
                RunInput(
                    profile=Profile(request="synthetic parser", allow_cla=True), sample_size=1
                ),
            )
            journal.next_run("evaluation")
            async with httpx.AsyncClient(
                transport=httpx.MockTransport(fixture_handler(case["name"]))
            ) as client:
                await InvestigationEngine(
                    client, journal, MemoryCredentialStore(), config, "evaluation"
                ).execute(run_id)
            saved = journal.run("evaluation", run_id)
            actual = (
                saved["report"]["assessments"][0]["gate"]
                if saved and saved["report"]
                else "NO_REPORT"
            )
            observed.append({"fixture": case["name"], "expected": case["gate"], "actual": actual})
    results = {
        "evaluated_at": datetime.now(UTC).isoformat(),
        "dataset": "25 manually specified SYNTHETIC regression scenarios",
        "real_world_evaluation": False,
        "total": len(observed),
        "gate_matches": sum(c["actual"] == c["expected"] for c in observed),
        "known_blocked": sum(c["expected"] == "BLOCKED" for c in observed),
        "false_clear": sum(
            c["expected"] != "CANDIDATE" and c["actual"] == "CANDIDATE" for c in observed
        ),
        "observations": observed,
        "limitations": [
            "Synthetic regression coverage only; not measured real-world precision/recall",
            "Real public examples and human labeling remain future evaluation work",
        ],
    }
    Path("docs/evaluation-results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items() if k != "observations"}, indent=2))
    if results["gate_matches"] != results["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
