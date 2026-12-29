"""Resume the existing bounded readiness investigation; never creates another run."""

import json
import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from oss_agent.api import create_app
from oss_agent.config import Settings


def main() -> None:
    path = Path("docs/live-investigation-results.json")
    result = json.loads(path.read_text(encoding="utf-8"))
    run_id = result["run_id"]
    with TestClient(create_app(Settings())) as client:
        response = client.post(f"/runs/{run_id}/resume", headers={"X-OSS-Agent": "local"})
        response.raise_for_status()
        deadline = time.monotonic() + 240
        while True:
            status = client.get(f"/runs/{run_id}").json()
            if status["status"] in {"completed", "paused", "cancelled", "failed"}:
                break
            if time.monotonic() > deadline:
                client.post(f"/runs/{run_id}/cancel", headers={"X-OSS-Agent": "local"})
                status = client.get(f"/runs/{run_id}").json()
                break
            time.sleep(0.5)
        response = client.get(f"/runs/{run_id}/report")
        report = response.json() if response.status_code == 200 else None
        events = client.get(f"/runs/{run_id}/events").text
    with TestClient(create_app(Settings())) as restarted:
        persisted = restarted.get(f"/runs/{run_id}/report").status_code == 200
    result.update(
        {
            "checked_at": datetime.now(UTC).isoformat(),
            "status": status["status"],
            "error": status.get("error"),
            "requests_used": status["requests_used"],
            "sse_events": events.count("event: progress"),
            "sse_replay": events,
            "report": report,
            "report_retrieved": report is not None,
            "report_survives_restart": persisted,
            "diagnostic": "One charged read confirmed HTTP 422 for ethereum/web3.py; same run resumed with invalid-scope coverage handling",
        }
    )
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in {"profile", "report", "sse_replay"}},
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
                                "repository",
                                "number",
                                "gate",
                                "difficulty",
                                "blockers",
                                "approvals",
                            ]
                        }
                        for a in report["assessments"]
                    ],
                    "evidence_count": len(report["evidence"]),
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 -- secret-safe CLI boundary
        print('{"error":"resume failed; inspect safe persisted job status"}')
        raise SystemExit(1) from None
