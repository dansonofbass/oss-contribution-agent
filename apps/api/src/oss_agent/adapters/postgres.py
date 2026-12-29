"""PostgreSQL dialect for the existing transactional journal, not a second workflow.

Migrations are explicit. Short database transactions take one advisory lock to bound
concurrency and preserve the journal's SQLite single-writer semantics. No lock is
held over HTTP. Use a pooled Neon URL; connections close after each transaction.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from oss_agent.adapters.journal import Journal

CONFLICT_KEYS = {
    "evidence": ("run_id", "id"),
    "assessments": ("run_id", "issue_id"),
    "cache": ("owner", "key"),
    "provider_state": ("owner", "provider"),
}
COLUMNS = {
    "evidence": ("run_id", "id", "issue_id", "body"),
    "assessments": ("run_id", "issue_id", "body"),
    "cache": ("owner", "key", "etag", "body", "fetched_at", "expires"),
    "provider_state": ("owner", "provider", "body"),
}


def dialect(sql: str) -> str:
    sql = sql.replace("?", "%s")
    if sql.startswith("INSERT OR REPLACE INTO "):
        sql = sql.replace("INSERT OR REPLACE", "INSERT", 1)
        table = sql.split()[2]
        keys = CONFLICT_KEYS[table]
        assignments = ",".join(f"{c}=excluded.{c}" for c in COLUMNS[table] if c not in keys)
        sql += f" ON CONFLICT ({','.join(keys)}) DO UPDATE SET {assignments}"
    return sql


class Row:
    def __init__(self, values: tuple[Any, ...], columns: list[str]) -> None:
        self.values, self.columns = values, columns

    def keys(self) -> list[str]:
        return self.columns

    def __getitem__(self, key: int | str) -> Any:
        return self.values[self.columns.index(key) if isinstance(key, str) else key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self.values)


class Cursor:
    def __init__(self, cursor: Any, returning: bool = False) -> None:
        self.cursor = cursor
        self.rowcount = cursor.rowcount
        self.lastrowid = cursor.fetchone()[0] if returning else None

    def fetchone(self) -> Row | None:
        row = self.cursor.fetchone()
        return Row(row, [c.name for c in self.cursor.description]) if row is not None else None

    def fetchall(self) -> list[Row]:
        return [Row(r, [c.name for c in self.cursor.description]) for r in self.cursor.fetchall()]

    def __iter__(self) -> Iterator[Row]:
        return iter(self.fetchall())


class Connection:
    row_factory: Any = None

    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def execute(self, sql: str, params: Any = ()) -> Cursor:
        if sql == "BEGIN IMMEDIATE":
            sql = "SELECT 1"
        sql = dialect(sql)
        returning = sql.startswith("INSERT INTO provider_usage(")
        if returning:
            sql += " RETURNING id"
        return Cursor(self.connection.execute(sql, params), returning)


class PostgresJournal(Journal):
    def __init__(self, url: str) -> None:
        self.url = url

    @contextmanager
    def connect(self) -> Iterator[Any]:
        import psycopg

        with psycopg.connect(self.url, connect_timeout=5) as db:
            db.execute("SET LOCAL statement_timeout=5000")
            db.execute("SELECT pg_advisory_xact_lock(746301)")
            yield Connection(db)
