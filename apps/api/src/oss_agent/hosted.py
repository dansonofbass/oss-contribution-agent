"""Durable guest authorization, expiring encrypted credentials, leases and quotas."""

import hashlib
import hmac
import json
import secrets
import time
from contextvars import ContextVar
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from pydantic import SecretStr

from oss_agent.adapters.journal import Journal
from oss_agent.config import Settings
from oss_agent.domain import ProviderName
from oss_agent.errors import AdapterError

request_owner: ContextVar[str] = ContextVar("owner", default="local-installation")
active_lease: ContextVar[tuple[str, str, str] | None] = ContextVar("lease", default=None)


class HostedState:
    def __init__(self, journal: Journal, config: Settings) -> None:
        self.journal, self.config = journal, config
        self.cipher = Fernet(config.credential_encryption_key.get_secret_value().encode())

    def digest(self, value: str) -> str:
        return hmac.new(
            self.config.session_secret.get_secret_value().encode(), value.encode(), hashlib.sha256
        ).hexdigest()

    def budget(self, kind: str, owner: str) -> None:
        if kind == "github" and not self.get("credential", owner + ":github", owner):
            self.reserve("github:anonymous-hour", 40, 3600)
        self.reserve(kind + ":global", 1000 if kind == "github" else 40, 86400)
        self.reserve(kind + ":" + owner, 180 if kind == "github" else 6, 3600)

    def get(self, kind: str, key: str, owner: str) -> dict[str, Any] | None:
        with self.journal.connect() as db:
            row = db.execute(
                "SELECT body FROM hosted_records WHERE kind=? AND key=? AND owner=? AND expires>?",
                (kind, key, owner, time.time()),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, kind: str, key: str, owner: str, body: dict[str, Any], ttl: int) -> None:
        with self.journal.connect() as db:
            db.execute(
                "INSERT INTO hosted_records VALUES(?,?,?,?,?) ON CONFLICT(kind,key) DO UPDATE SET owner=excluded.owner,body=excluded.body,expires=excluded.expires",
                (kind, key, owner, json.dumps(body), time.time() + ttl),
            )

    def delete(self, kind: str, key: str, owner: str) -> None:
        with self.journal.connect() as db:
            db.execute(
                "DELETE FROM hosted_records WHERE kind=? AND key=? AND owner=?", (kind, key, owner)
            )

    def session(self, old: str | None = None) -> tuple[str, str]:
        owner = self.resolve(old) if old else secrets.token_hex(24)
        if not owner:
            raise AdapterError("session_expired")
        token = secrets.token_urlsafe(48)
        self.put("session", self.digest(token), "session", {"owner": owner}, 86400)
        if old:
            self.delete("session", self.digest(old), "session")
        return token, owner

    def resolve(self, token: str | None) -> str | None:
        if not token or len(token) > 128:
            return None
        row = self.get("session", self.digest(token), "session")
        return row["owner"] if row else None

    def reserve(self, bucket: str, limit: int, seconds: int, amount: int = 1) -> None:
        key = f"{bucket}:{int(time.time()) // seconds}"
        with self.journal.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT body FROM hosted_records WHERE kind='quota' AND key=?", (key,)
            ).fetchone()
            count = json.loads(row[0])["count"] if row else 0
            if count + amount > limit:
                raise AdapterError("hosted_quota_exhausted", str(seconds))
            db.execute(
                "INSERT INTO hosted_records VALUES('quota',?,'global',?,?) ON CONFLICT(kind,key) DO UPDATE SET body=excluded.body,expires=excluded.expires",
                (key, json.dumps({"count": count + amount}), time.time() + seconds * 2),
            )

    def lease(self, owner: str, run_id: str, key: str) -> str | None:
        with self.journal.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status FROM runs WHERE owner=? AND id=?", (owner, run_id)
            ).fetchone()
            if not row:
                raise AdapterError("run_not_found")
            prior = db.execute(
                "SELECT body,expires FROM hosted_records WHERE kind='lease' AND key=?", (run_id,)
            ).fetchone()
            if prior:
                body = json.loads(prior[0])
                if body.get("key") == key or prior[1] > time.time():
                    return None
            if row[0] not in {"queued", "running"}:
                return None
            token = secrets.token_hex(24)
            db.execute(
                "INSERT INTO hosted_records VALUES('lease',?,?,?,?) ON CONFLICT(kind,key) DO UPDATE SET body=excluded.body,expires=excluded.expires",
                (run_id, owner, json.dumps({"token": token, "key": key}), time.time() + 90),
            )
            db.execute("UPDATE runs SET status='running' WHERE id=? AND owner=?", (run_id, owner))
            return token

    def release(self, owner: str, run_id: str, token: str) -> None:
        with self.journal.connect() as db:
            row = db.execute(
                "SELECT body FROM hosted_records WHERE kind='lease' AND key=? AND owner=?",
                (run_id, owner),
            ).fetchone()
            if row and json.loads(row[0])["token"] == token:
                db.execute(
                    "UPDATE hosted_records SET expires=0 WHERE kind='lease' AND key=? AND owner=?",
                    (run_id, owner),
                )
                db.execute(
                    "UPDATE runs SET status='queued' WHERE id=? AND owner=? AND status='running'",
                    (run_id, owner),
                )

    def logout(self, token: str, owner: str) -> None:
        self.delete("session", self.digest(token), "session")
        with self.journal.connect() as db:
            db.execute("DELETE FROM hosted_records WHERE owner=?", (owner,))

    def cleanup(self) -> None:
        with self.journal.connect() as db:
            db.execute("DELETE FROM hosted_records WHERE expires<?", (time.time(),))
            db.execute("DELETE FROM cache WHERE expires<?", (time.time(),))


class EncryptedCredentialStore:
    def __init__(self, state: HostedState) -> None:
        self.state = state

    def get(self, owner: str, provider: ProviderName) -> SecretStr | None:
        row = self.state.get("credential", owner + ":" + provider.value, owner)
        if not row:
            return None
        try:
            return SecretStr(
                self.state.cipher.decrypt(row["ciphertext"].encode(), ttl=3600).decode()
            )
        except (InvalidToken, ValueError):
            self.delete(owner, provider)
            return None

    def set(self, owner: str, provider: ProviderName, value: SecretStr) -> None:
        self.state.put(
            "credential",
            owner + ":" + provider.value,
            owner,
            {"ciphertext": self.state.cipher.encrypt(value.get_secret_value().encode()).decode()},
            3600,
        )

    def delete(self, owner: str, provider: ProviderName) -> None:
        self.state.delete("credential", owner + ":" + provider.value, owner)
