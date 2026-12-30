"""Deferred GitHub App user authorization. Fixed endpoints; never installs an App."""

import base64
import hashlib
import json
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import httpx
from pydantic import SecretStr

from oss_agent.adapters.journal import Journal, now
from oss_agent.config import Settings
from oss_agent.domain import CredentialStore, ProviderName
from oss_agent.errors import AdapterError
from oss_agent.hosted import HostedState


class GitHubAuthorization:
    def __init__(
        self,
        config: Settings,
        client: httpx.AsyncClient,
        credentials: CredentialStore,
        state: HostedState | None = None,
        journal: Journal | None = None,
    ) -> None:
        self.config, self.client, self.credentials, self.state = config, client, credentials, state
        self.pending: dict[str, tuple[dict[str, Any], float]] = {}
        self.journal = journal or (state.journal if state else None)

    def enabled(self) -> None:
        if not self.config.github_app_enabled or not self.config.github_app_client_id:
            raise AdapterError("github_app_not_configured")

    def put(self, owner: str, value: dict[str, Any], ttl: int = 600) -> None:
        if self.state:
            encrypted = self.state.cipher.encrypt(json.dumps(value).encode()).decode()
            self.state.put("oauth", owner, owner, {"encrypted": encrypted}, ttl)
        else:
            self.pending[owner] = (value, time.time() + ttl)

    def get(self, owner: str, consume: bool = False) -> dict[str, Any]:
        if self.state:
            row = self.state.get("oauth", owner, owner)
            value = (
                json.loads(self.state.cipher.decrypt(row["encrypted"].encode()).decode())
                if row
                else None
            )
            if consume:
                self.state.delete("oauth", owner, owner)
        else:
            pending = self.pending.get(owner)
            value = pending[0] if pending and pending[1] > time.time() else None
            if consume:
                self.pending.pop(owner, None)
        if not value:
            raise AdapterError("authorization_expired_or_replayed")
        return dict(value)

    async def post(self, url: str, data: dict[str, str]) -> dict[str, Any]:
        response = await self.client.post(
            url, data=data, headers={"Accept": "application/json"}, follow_redirects=False
        )
        if response.status_code != 200:
            raise AdapterError("authorization_failed")
        result = response.json()
        if not isinstance(result, dict):
            raise AdapterError("authorization_invalid_response")
        return result

    def start(self, owner: str) -> str:
        self.enabled()
        if (
            not self.config.github_app_client_secret.get_secret_value()
            or not self.config.app_base_url.startswith("https://")
        ):
            raise AdapterError("github_web_flow_not_configured")
        verifier = secrets.token_urlsafe(48)
        state = secrets.token_urlsafe(32)
        self.put(owner, {"state": state, "verifier": verifier})
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )
        return "https://github.com/login/oauth/authorize?" + urlencode(
            {
                "client_id": self.config.github_app_client_id,
                "redirect_uri": self.config.app_base_url.rstrip("/") + "/api/auth/github/callback",
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )

    async def accept(self, owner: str, data: dict[str, Any]) -> dict[str, object]:
        token = data.get("access_token")
        if not isinstance(token, str) or not token:
            raise AdapterError("authorization_denied")
        response = await self.client.get(
            "https://api.github.com/user",
            headers={"Authorization": "Bearer " + token},
            follow_redirects=False,
        )
        user = response.json() if response.status_code == 200 else {}
        if not isinstance(user.get("id"), int) or not isinstance(user.get("login"), str):
            raise AdapterError("identity_verification_failed")
        self.credentials.set(owner, ProviderName.GITHUB, SecretStr(token))
        if self.journal:
            # Public identity comes only from GitHub /user, never browser input.
            avatar = user.get("avatar_url")
            from urllib.parse import urlparse

            url = urlparse(avatar) if isinstance(avatar, str) else None
            safe_avatar = (
                avatar
                if url
                and url.scheme == "https"
                and url.hostname == "avatars.githubusercontent.com"
                and not url.username
                and not url.password
                and url.path == f"/u/{user['id']}"
                else None
            )
            self.journal.provider_state(
                owner,
                "github_identity",
                {
                    "login": user["login"],
                    "avatar_url": safe_avatar,
                    "verified_at": now(),
                    "expires_at": time.time()
                    + min(3600, max(1, int(data.get("expires_in", 3600)))),
                },
            )
        # Access expires in the vault after one hour. Reauthorize rather than keeping
        # refresh tokens indefinitely; a browser can never supply a trusted identity.
        return {"status": "connected", "reauthorize_after_seconds": 3600}

    async def callback(self, owner: str, code: str, state: str) -> dict[str, object]:
        self.enabled()
        prior = self.get(owner, consume=True)
        if not secrets.compare_digest(prior.get("state", ""), state):
            raise AdapterError("authorization_state_mismatch")
        data = await self.post(
            "https://github.com/login/oauth/access_token",
            {
                "client_id": self.config.github_app_client_id,
                "client_secret": self.config.github_app_client_secret.get_secret_value(),
                "code": code,
                "code_verifier": prior["verifier"],
                "redirect_uri": self.config.app_base_url.rstrip("/") + "/api/auth/github/callback",
            },
        )
        return await self.accept(owner, data)

    async def device_start(self, owner: str) -> dict[str, object]:
        self.enabled()
        if self.config.fieldwork_mode != "local":
            raise AdapterError("device_flow_local_only")
        data = await self.post(
            "https://github.com/login/device/code", {"client_id": self.config.github_app_client_id}
        )
        interval = max(5, int(data.get("interval", 5)))
        ttl = min(900, int(data.get("expires_in", 900)))
        if data.get("verification_uri") != "https://github.com/login/device":
            raise AdapterError("invalid_device_verification_uri")
        self.put(
            owner,
            {
                "device_code": data["device_code"],
                "interval": interval,
                "next_poll": time.time() + interval,
            },
            ttl,
        )
        return {
            "user_code": data["user_code"],
            "verification_uri": data["verification_uri"],
            "interval": interval,
            "expires_in": ttl,
        }

    async def device_poll(self, owner: str) -> dict[str, object]:
        self.enabled()
        if self.config.fieldwork_mode != "local":
            raise AdapterError("device_flow_local_only")
        prior = self.get(owner)
        if time.time() < prior["next_poll"]:
            raise AdapterError("device_poll_too_early")
        data = await self.post(
            "https://github.com/login/oauth/access_token",
            {
                "client_id": self.config.github_app_client_id,
                "device_code": prior["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            },
        )
        error = data.get("error")
        if error in {"authorization_pending", "slow_down"}:
            if error == "slow_down":
                prior["interval"] += 5
            prior["next_poll"] = time.time() + prior["interval"]
            # Do not extend the original expiration on every poll.
            row = self.pending.get(owner)
            self.put(owner, prior, max(1, int(row[1] - time.time())) if row else 1)
            return {"status": error, "interval": prior["interval"]}
        self.get(owner, consume=True)
        if error:
            raise AdapterError("device_" + str(error))
        return await self.accept(owner, data)

    def cancel(self, owner: str) -> None:
        if self.state:
            self.state.delete("oauth", owner, owner)
        self.pending.pop(owner, None)
        self.credentials.delete(owner, ProviderName.GITHUB)
        if self.journal:
            self.journal.provider_state(owner, "github_identity", {})
