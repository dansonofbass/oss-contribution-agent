"""One explicitly invoked public-data investigation; never performs inference."""

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from oss_agent.api import create_app
from oss_agent.config import Settings


def main() -> None:
    ledger = Path("data/milestone-3-investigation-attempt.json")
    ledger.parent.mkdir(exist_ok=True)
    with ledger.open("x", encoding="utf-8") as file:
        file.write(json.dumps({"started_at": datetime.now(UTC).isoformat()}))
    profile = {
        "request": "Find issues",
        "languages": ["Python", "TypeScript"],
        "skills": ["Python", "TypeScript", "Node.js", "React"],
        "frameworks": ["Node.js", "React"],
        "interests": ["fintech", "payments", "blockchain"],
        "repositories": ["stripe/stripe-python", "ethereum/web3.py"],
        "min_stars": 1000,
        "max_difficulty": 3,
        "allow_cla": True,
        "allow_dco": True,
        "updated_since": (datetime.now(UTC) - timedelta(days=90)).date().isoformat(),
    }
    headers = {"X-OSS-Agent": "local"}
    with TestClient(create_app(Settings())) as client:
        response = client.post(
            "/runs",
            headers=headers,
            json={
                "profile": profile,
                "candidate_limit": 2,
                "repository_limit": 2,
                "sample_size": 3,
                "request_budget": 160,
                "pages": 1,
                "use_ai": False,
            },
        )
        response.raise_for_status()
        run_id = response.json()["id"]
        ledger.write_text(json.dumps({"run_id": run_id}), encoding="utf-8")
        deadline = time.monotonic() + 240
        while True:
            status = client.get(f"/runs/{run_id}").json()
            if status["status"] in {"completed", "paused", "cancelled", "failed"}:
                break
            if time.monotonic() > deadline:
                client.post(f"/runs/{run_id}/cancel", headers=headers)
                status = client.get(f"/runs/{run_id}").json()
                break
            time.sleep(0.5)
        report_response = client.get(f"/runs/{run_id}/report")
        report = report_response.json() if report_response.status_code == 200 else None
        events = client.get(f"/runs/{run_id}/events").text
        verified = client.get(f"/runs/{run_id}/report").status_code == 200
    # Confirm storage can be reopened after worker shutdown.
    with TestClient(create_app(Settings())) as restarted:
        persisted = restarted.get(f"/runs/{run_id}/report").status_code == 200
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "run_id": run_id,
        "profile": profile,
        "status": status["status"],
        "error": status.get("error"),
        "requests_used": status["requests_used"],
        "request_budget": 160,
        "sse_events": events.count("event: progress"),
        "sse_replay": events,
        "report_retrieved": verified,
        "report_survives_restart": persisted,
        "report": report,
        "mode": "live-public-github-no-llm",
    }
    Path("docs/live-investigation-results.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in {"profile", "sse_replay", "report"}},
            indent=2,
        )
    )
    if report:
        print(
            json.dumps(
                {
                    "assessments": [
                        {
                            k: a[k]
                            for k in [
                                "issue_id",
                                "repository",
                                "number",
                                "url",
                                "gate",
                                "difficulty",
                                "blockers",
                                "approvals",
                            ]
                        }
                        for a in report["assessments"]
                    ],
                    "evidence_count": len(report["evidence"]),
                    "repository_count": len(report["repositories"]),
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    try:
        main()
    except FileExistsError:
        print('{"error":"live investigation already attempted; inspect its ledger"}')
        raise SystemExit(1) from None
    except Exception:  # noqa: BLE001 -- never expose credential-bearing validation tracebacks
        print('{"error":"live investigation failed; inspect persisted safe job status"}')
        raise SystemExit(1) from None
