"""Opt-in disposable PostgreSQL integration; never loads DATABASE_URL or .env."""

import os
import uuid
from pathlib import Path

import pytest
from oss_agent.adapters.postgres import PostgresJournal
from oss_agent.domain import Profile
from oss_agent.investigation import RunInput


@pytest.mark.skipif(
    not os.getenv("FIELDWORK_TEST_DATABASE_URL"),
    reason="No disposable PostgreSQL test service configured",
)
def test_real_postgres_migration_and_journal():
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    url = os.environ["FIELDWORK_TEST_DATABASE_URL"]
    schema = "fieldwork_test_" + uuid.uuid4().hex
    with psycopg.connect(url) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        isolated = make_conninfo(url, options="-c search_path=" + schema)
        with psycopg.connect(isolated) as db:
            db.execute(Path("migrations/001_hosted.sql").read_text())
            db.execute(Path("migrations/001_hosted.sql").read_text())
        journal = PostgresJournal(isolated)
        run = journal.create_run(
            "a", RunInput(profile=Profile(request="synthetic PostgreSQL test"))
        )
        assert journal.run("b", run) is None
        assert journal.next_run("a") == run
        journal.charge_request("a", run, 10)
        journal.checkpoint("a", run, 0, {"synthetic": True}, "VALIDATE", [])
        assert journal.run("a", run)["stage"] == 1
        assert len(journal.events("a", run)) == 2
        journal.cache_set("a", "key", {"public": True})
        journal.cache_set("a", "key", {"public": False})
        assert journal.cache_get("a", "key")["body"] == {"public": False}
        usage = journal.reserve_llm("a", run, "synthetic:free", 100, 1)
        journal.finish_llm(usage, {"cost": 0}, "invalid_output")
        assert journal.usage("a", run)[0]["status"] == "invalid_output"
    finally:
        with psycopg.connect(url) as db:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
