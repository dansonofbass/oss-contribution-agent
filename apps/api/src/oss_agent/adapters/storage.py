import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from oss_agent.domain import Profile, Report


class Store:
    """Versioned transactional SQL migration; no credentials stored here."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 3:
                raise RuntimeError("Database schema is newer than this application")
            if version == 0:
                db.execute(
                    "CREATE TABLE reports (id TEXT PRIMARY KEY, owner TEXT NOT NULL, profile TEXT NOT NULL, report TEXT NOT NULL)"
                )
                db.execute("PRAGMA user_version=1")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def save(self, owner: str, profile: Profile, report: Report) -> str:
        report_id = str(uuid4())
        with self.connect() as db:
            db.execute(
                "INSERT INTO reports VALUES (?, ?, ?, ?)",
                (report_id, owner, profile.model_dump_json(), report.model_dump_json()),
            )
        return report_id

    def get(self, owner: str, report_id: str) -> Report | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT report FROM reports WHERE id=? AND owner=?", (report_id, owner)
            ).fetchone()
        return Report.model_validate_json(row[0]) if row else None
