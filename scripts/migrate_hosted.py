"""Owner-invoked schema deployment. Reads DATABASE_URL only, never root .env."""

import os
from pathlib import Path

import psycopg

if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5) as db:
        db.execute(Path("migrations/001_hosted.sql").read_text())
    print("Hosted schema version 1 applied transactionally.")
