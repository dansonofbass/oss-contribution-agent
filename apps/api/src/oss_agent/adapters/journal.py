"""Transactional workflow journal, migration 2; one local worker is supported."""

import hashlib
import json
import sqlite3
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from oss_agent.adapters.storage import Store
from oss_agent.errors import AdapterError
from oss_agent.investigation import Event, InvestigationReport, RunInput, Source


def now() -> str:
    return datetime.now(UTC).isoformat()


class Journal(Store):
    budget_guard: Callable[[str, str], None] | None = None

    def validate_fence(self, db: Any) -> None:
        from oss_agent.hosted import active_lease

        lease = active_lease.get()
        if lease is None:
            return
        run_id, owner, token = lease
        row = db.execute(
            "SELECT body,expires FROM hosted_records WHERE kind='lease' AND key=? AND owner=?",
            (run_id, owner),
        ).fetchone()
        if not row or row[1] <= time.time() or json.loads(row[0]).get("token") != token:
            raise AdapterError("checkpoint_interrupted")

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        with self.connect() as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            if db.execute("PRAGMA user_version").fetchone()[0] < 2:
                statements = [
                    "CREATE TABLE runs (id TEXT PRIMARY KEY, owner TEXT NOT NULL, input TEXT NOT NULL, stage INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'queued', checkpoint TEXT NOT NULL DEFAULT '{}', report TEXT, error TEXT, cancel INTEGER NOT NULL DEFAULT 0, pause INTEGER NOT NULL DEFAULT 0, retry_at REAL, requests INTEGER NOT NULL DEFAULT 0, updated TEXT NOT NULL)",
                    "CREATE TABLE events (run_id TEXT NOT NULL, seq INTEGER NOT NULL, stage TEXT NOT NULL, status TEXT NOT NULL, at TEXT NOT NULL, detail TEXT NOT NULL, PRIMARY KEY(run_id,seq))",
                    "CREATE TABLE evidence (run_id TEXT NOT NULL, id TEXT NOT NULL, issue_id INTEGER, body TEXT NOT NULL, PRIMARY KEY(run_id,id))",
                    "CREATE TABLE assessments (run_id TEXT NOT NULL, issue_id INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY(run_id,issue_id))",
                    "CREATE TABLE profiles (id TEXT PRIMARY KEY, owner TEXT NOT NULL, body TEXT NOT NULL)",
                    "CREATE TABLE cache (owner TEXT NOT NULL, key TEXT NOT NULL, etag TEXT, body TEXT NOT NULL, fetched_at TEXT NOT NULL, expires REAL NOT NULL, PRIMARY KEY(owner,key))",
                    "CREATE TABLE provider_state (owner TEXT NOT NULL, provider TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(owner,provider))",
                    "CREATE TABLE provider_usage (id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, run_id TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, at REAL NOT NULL, estimated_tokens INTEGER NOT NULL, actual TEXT, status TEXT NOT NULL)",
                ]
                for statement in statements:
                    db.execute(statement)
                db.execute("PRAGMA user_version=2")
            if db.execute("PRAGMA user_version").fetchone()[0] < 3:
                db.execute(
                    "CREATE TABLE saved_issues (owner TEXT NOT NULL, issue_id INTEGER NOT NULL, run_id TEXT NOT NULL, saved_at TEXT NOT NULL, PRIMARY KEY(owner,issue_id))"
                )
                db.execute("PRAGMA user_version=3")

    def _event(
        self, db: sqlite3.Connection, run_id: str, stage: str, status: str, detail: str
    ) -> None:
        db.execute(
            "INSERT INTO events SELECT ?, COALESCE(MAX(seq),0)+1, ?, ?, ?, ? FROM events WHERE run_id=?",
            (run_id, stage, status, now(), detail, run_id),
        )

    def create_run(self, owner: str, request: RunInput) -> str:
        run_id = str(uuid4())
        with self.connect() as db:
            db.execute(
                "INSERT INTO runs(id,owner,input,updated) VALUES(?,?,?,?)",
                (run_id, owner, request.model_dump_json(), now()),
            )
            self._event(db, run_id, "VALIDATE", "queued", "Investigation queued")
        return run_id

    def run(self, owner: str, run_id: str) -> dict[str, Any] | None:
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM runs WHERE owner=? AND id=?", (owner, run_id)
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        for name in ["input", "checkpoint", "report"]:
            result[name] = json.loads(result[name]) if result[name] else None
        return result

    def history(self, owner: str) -> list[dict[str, Any]]:
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            return [
                {
                    **{k: value for k, value in dict(r).items() if k != "input"},
                    "profile": json.loads(r["input"])["profile"],
                }
                for r in db.execute(
                    "SELECT id,status,stage,updated,error,retry_at,input FROM runs WHERE owner=? ORDER BY updated DESC LIMIT 100",
                    (owner,),
                )
            ]

    def next_run(self, owner: str) -> str | None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id FROM runs WHERE owner=? AND status='queued' ORDER BY updated LIMIT 1",
                (owner,),
            ).fetchone()
            if not row:
                return None
            db.execute("UPDATE runs SET status='running',updated=? WHERE id=?", (now(), row[0]))
            return str(row[0])

    def recover(self, owner: str) -> None:
        with self.connect() as db:
            for (run_id,) in db.execute(
                "SELECT id FROM runs WHERE owner=? AND status='running'", (owner,)
            ).fetchall():
                db.execute(
                    "UPDATE runs SET status='paused',error='process_interrupted',updated=? WHERE id=?",
                    (now(), run_id),
                )
                self._event(
                    db, run_id, "CHECKPOINT", "paused", "Process interrupted; resume explicitly"
                )

    def checkpoint(
        self,
        owner: str,
        run_id: str,
        expected: int,
        state: dict[str, Any],
        stage_name: str,
        sources: list[Source],
        report: InvestigationReport | None = None,
    ) -> None:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self.validate_fence(db)
            status = "completed" if report else "running"
            updated = db.execute(
                "UPDATE runs SET stage=stage+1,checkpoint=?,report=?,status=?,updated=? WHERE owner=? AND id=? AND stage=? AND status='running' AND cancel=0 AND pause=0",
                (
                    json.dumps(state),
                    report.model_dump_json() if report else None,
                    status,
                    now(),
                    owner,
                    run_id,
                    expected,
                ),
            )
            if updated.rowcount != 1:
                raise AdapterError("checkpoint_interrupted")
            for source in sources:
                db.execute(
                    "INSERT OR REPLACE INTO evidence VALUES(?,?,?,?)",
                    (run_id, source.id, None, source.model_dump_json()),
                )
            if report:
                for assessment in report.assessments:
                    db.execute(
                        "INSERT OR REPLACE INTO assessments VALUES(?,?,?)",
                        (run_id, assessment.issue_id, assessment.model_dump_json()),
                    )
            self._event(
                db,
                run_id,
                stage_name,
                status,
                "Stage completed" if not report else "Report ready; awaiting user selection",
            )

    def control(
        self, owner: str, run_id: str, action: str, request_budget: int | None = None
    ) -> bool:
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status,retry_at FROM runs WHERE owner=? AND id=?", (owner, run_id)
            ).fetchone()
            if not row:
                return False
            status, retry_at = row
            if action == "resume":
                if status not in {"paused", "cancelled", "failed"} or (
                    retry_at and retry_at > time.time()
                ):
                    raise AdapterError("invalid_transition_or_retry_not_due")
                if request_budget is not None:
                    saved = db.execute(
                        "SELECT input,requests FROM runs WHERE id=?", (run_id,)
                    ).fetchone()
                    body = json.loads(saved[0])
                    if not max(saved[1] + 1, body["request_budget"]) <= request_budget <= 500:
                        raise AdapterError("invalid_transition_budget")
                    body["request_budget"] = request_budget
                    db.execute("UPDATE runs SET input=? WHERE id=?", (json.dumps(body), run_id))
                db.execute(
                    "UPDATE runs SET status='queued',cancel=0,pause=0,error=NULL,retry_at=NULL,updated=? WHERE id=?",
                    (now(), run_id),
                )
                self._event(db, run_id, "CONTROL", "queued", "Resumed from last durable checkpoint")
            elif action in {"cancel", "pause"}:
                if status not in {"queued", "running"}:
                    raise AdapterError("invalid_transition")
                column = "cancel" if action == "cancel" else "pause"
                new_status = "cancelled" if action == "cancel" else "paused"
                db.execute(
                    f"UPDATE runs SET {column}=1,status=?,updated=? WHERE id=?",
                    (new_status, now(), run_id),
                )
                self._event(db, run_id, "CONTROL", new_status, "User requested " + action)
            else:
                raise ValueError("Unknown control")
        return True

    def stop(
        self, owner: str, run_id: str, status: str, error: str, retry_at: float | None = None
    ) -> None:
        with self.connect() as db:
            changed = db.execute(
                "UPDATE runs SET status=?,error=?,retry_at=?,updated=? WHERE owner=? AND id=? AND status='running'",
                (status, error, retry_at, now(), owner, run_id),
            )
            if changed.rowcount:
                self._event(db, run_id, "CONTROL", status, error)

    def charge_request(self, owner: str, run_id: str, budget: int) -> None:
        if self.budget_guard:
            self.budget_guard("github", owner)
        with self.connect() as db:
            self.validate_fence(db)
            changed = db.execute(
                "UPDATE runs SET requests=requests+1 WHERE owner=? AND id=? AND requests<? AND status='running' AND cancel=0 AND pause=0",
                (owner, run_id, budget),
            )
            if changed.rowcount != 1:
                raise AdapterError("request_budget_or_interrupt")

    def events(self, owner: str, run_id: str, after: int = 0) -> list[Event]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT e.seq,e.stage,e.status,e.at,e.detail FROM events e JOIN runs r ON r.id=e.run_id WHERE r.owner=? AND r.id=? AND e.seq>? ORDER BY e.seq LIMIT 1000",
                (owner, run_id, after),
            ).fetchall()
        return [Event(seq=r[0], stage=r[1], status=r[2], at=r[3], detail=r[4]) for r in rows]

    def sources(self, owner: str, run_id: str, issue_id: int | None = None) -> list[Source]:
        with self.connect() as db:
            if issue_id is not None:
                row = db.execute(
                    "SELECT a.body FROM assessments a JOIN runs r ON r.id=a.run_id WHERE r.owner=? AND r.id=? AND a.issue_id=?",
                    (owner, run_id, issue_id),
                ).fetchone()
                if row:
                    ids = set(json.loads(row[0])["evidence_ids"])
                else:
                    saved = db.execute(
                        "SELECT checkpoint FROM runs WHERE owner=? AND id=?", (owner, run_id)
                    ).fetchone()
                    partial = json.loads(saved[0]).get("assessments", []) if saved else []
                    ids = {
                        eid
                        for a in partial
                        if a["issue_id"] == issue_id
                        for eid in a["evidence_ids"]
                    }
            else:
                ids = None
            rows = db.execute(
                "SELECT e.body FROM evidence e JOIN runs r ON r.id=e.run_id WHERE r.owner=? AND r.id=?",
                (owner, run_id),
            ).fetchall()
        return [
            source
            for row in rows
            if (source := Source.model_validate_json(row[0])) and (ids is None or source.id in ids)
        ]

    def cache_get(self, owner: str, key: str) -> dict[str, Any] | None:
        key = hashlib.sha256(key.encode()).hexdigest()
        with self.connect() as db:
            row = db.execute(
                "SELECT etag,body,fetched_at,expires FROM cache WHERE owner=? AND key=?",
                (owner, key),
            ).fetchone()
        return (
            {"etag": row[0], "body": json.loads(row[1]), "fetched_at": row[2], "expires": row[3]}
            if row
            else None
        )

    def cache_set(
        self,
        owner: str,
        key: str,
        body: Any,
        etag: str | None = None,
        ttl: int = 300,
        fetched_at: str | None = None,
    ) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO cache VALUES(?,?,?,?,?,?)",
                (
                    owner,
                    hashlib.sha256(key.encode()).hexdigest(),
                    etag,
                    json.dumps(body),
                    fetched_at or now(),
                    time.time() + ttl,
                ),
            )

    def provider_state(
        self, owner: str, provider: str, state: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        with self.connect() as db:
            if state is not None:
                db.execute(
                    "INSERT OR REPLACE INTO provider_state VALUES(?,?,?)",
                    (owner, provider, json.dumps(state)),
                )
                return state
            row = db.execute(
                "SELECT body FROM provider_state WHERE owner=? AND provider=?", (owner, provider)
            ).fetchone()
        return json.loads(row[0]) if row else {}

    def reserve_llm(
        self, owner: str, run_id: str, model: str, estimated: int, max_calls: int
    ) -> int:
        if self.budget_guard:
            self.budget_guard("llm", owner)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = time.time()
            row = db.execute(
                "SELECT COUNT(*),COALESCE(SUM(estimated_tokens),0) FROM provider_usage WHERE owner=? AND provider='openrouter' AND at>?",
                (owner, current - 60),
            ).fetchone()
            day = db.execute(
                "SELECT COUNT(*) FROM provider_usage WHERE owner=? AND provider='openrouter' AND at>?",
                (owner, current - 86400),
            ).fetchone()[0]
            count = db.execute(
                "SELECT COUNT(*) FROM provider_usage WHERE owner=? AND run_id=?", (owner, run_id)
            ).fetchone()[0]
            if count >= max_calls:
                raise AdapterError("budget_exhausted")
            if row[0] >= 5 or row[1] + estimated > 8000 or day >= 40:
                raise AdapterError("local_quota_exhausted", "60" if day < 40 else "86400")
            cursor = db.execute(
                "INSERT INTO provider_usage(owner,run_id,provider,model,at,estimated_tokens,status) VALUES(?,?,'openrouter',?,?,?,'reserved')",
                (owner, run_id, model, current, estimated),
            )
            assert cursor.lastrowid is not None
            return cursor.lastrowid

    def finish_llm(self, usage_id: int, actual: dict[str, Any], status: str) -> None:
        safe = {
            k: v
            for k, v in actual.items()
            if k in {"prompt_tokens", "completion_tokens", "total_tokens", "cost"}
            and isinstance(v, (int, float))
        }
        with self.connect() as db:
            db.execute(
                "UPDATE provider_usage SET actual=CASE WHEN ?='{}' AND actual IS NOT NULL THEN actual ELSE ? END,status=? WHERE id=?",
                (json.dumps(safe), json.dumps(safe), status, usage_id),
            )

    def usage(self, owner: str, run_id: str) -> list[dict[str, Any]]:
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in db.execute(
                    "SELECT provider,model,at,estimated_tokens,actual,status FROM provider_usage WHERE owner=? AND run_id=? ORDER BY id",
                    (owner, run_id),
                )
            ]

    def profile(self, owner: str, body: dict[str, Any] | None = None) -> str | list[dict[str, Any]]:
        with self.connect() as db:
            if body is not None:
                profile_id = str(uuid4())
                db.execute(
                    "INSERT INTO profiles VALUES(?,?,?)", (profile_id, owner, json.dumps(body))
                )
                return profile_id
            return [
                {"id": row[0], "profile": json.loads(row[1])}
                for row in db.execute("SELECT id,body FROM profiles WHERE owner=?", (owner,))
            ]

    def save_issue(self, owner: str, issue_id: int, run_id: str) -> bool:
        with self.connect() as db:
            if not db.execute(
                "SELECT 1 FROM assessments a JOIN runs r ON r.id=a.run_id WHERE r.owner=? AND a.run_id=? AND a.issue_id=?",
                (owner, run_id, issue_id),
            ).fetchone():
                return False
            db.execute(
                "INSERT INTO saved_issues VALUES(?,?,?,?) ON CONFLICT(owner,issue_id) DO UPDATE SET run_id=excluded.run_id,saved_at=excluded.saved_at",
                (owner, issue_id, run_id, now()),
            )
        return True

    def saved_issues(self, owner: str) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT s.run_id,s.saved_at,a.body FROM saved_issues s JOIN assessments a ON a.run_id=s.run_id AND a.issue_id=s.issue_id JOIN runs r ON r.id=s.run_id AND r.owner=s.owner WHERE s.owner=? ORDER BY s.saved_at DESC",
                (owner,),
            ).fetchall()
        return [
            {"run_id": row[0], "saved_at": row[1], "assessment": json.loads(row[2])} for row in rows
        ]

    def unsave_issue(self, owner: str, issue_id: int) -> None:
        with self.connect() as db:
            db.execute("DELETE FROM saved_issues WHERE owner=? AND issue_id=?", (owner, issue_id))
