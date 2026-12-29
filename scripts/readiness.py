"""Explicitly invoked, bounded live audit. Never prints keys or upstream bodies."""

import argparse
import asyncio
import json
import re
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import httpx
from dotenv import dotenv_values
from oss_agent.adapters.providers import OnlineProvider
from oss_agent.config import Settings
from oss_agent.domain import ProviderName
from oss_agent.errors import AdapterError


def local_checks() -> dict[str, object]:
    result: dict[str, object] = {"checked_at": datetime.now(UTC).isoformat()}
    # Prove ignore behavior without changing or initializing the working tree.
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(["git", "init", "--quiet", temp], check=True, capture_output=True)
        checked = subprocess.run(
            [
                "git",
                f"--git-dir={temp}/.git",
                f"--work-tree={Path.cwd()}",
                "check-ignore",
                "--no-index",
                ".env",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        result["env_ignored_by_rules"] = checked.returncode == 0
    result["git_repository_initialized"] = Path(".git").exists()
    return result


async def main(smoke_enabled: bool = False) -> None:
    result = await asyncio.to_thread(local_checks)
    values = dotenv_values(".env")
    config = Settings()
    fields = ["github_read_token", "groq_api_key", "gemini_api_key", "openrouter_api_key"]
    result["env_exists"] = Path(".env").is_file()
    result["configured"] = {name: bool(getattr(config, name).get_secret_value()) for name in fields}
    result["env_values_loaded"] = {
        name: bool(values.get(name.upper()))
        and values.get(name.upper()) == getattr(config, name).get_secret_value()
        for name in fields
    }
    result["paid_enabled"] = config.allow_paid_models
    result["github_write_enabled"] = config.github_write_enabled
    async with httpx.AsyncClient(timeout=25, trust_env=False, follow_redirects=False) as client:
        token = config.github_read_token.get_secret_value()
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        try:
            response = await client.get(
                "https://api.github.com/repos/python/cpython", headers=headers
            )
            result["github"] = {
                "http_status": response.status_code,
                "public_repo_confirmed": response.status_code == 200
                and response.json().get("private") is False,
                "rate_remaining": response.headers.get("x-ratelimit-remaining"),
                "rate_reset": response.headers.get("x-ratelimit-reset"),
            }
        except httpx.HTTPError:
            result["github"] = {"status": "network_unavailable"}
        for name in [ProviderName.GROQ, ProviderName.GEMINI, ProviderName.OPENROUTER]:
            key = getattr(config, name.value + "_api_key")
            if not key.get_secret_value() and name != ProviderName.OPENROUTER:
                result[name.value] = {"status": "not_configured"}
                continue
            provider = OnlineProvider(name, key, client)
            try:
                models = await provider.catalog()
                entry: dict[str, object] = {
                    "status": "catalog_reachable"
                    if key.get_secret_value()
                    else "public_catalog_reachable_credential_missing",
                    "model_count": len(models),
                    "account_free_eligibility": "unknown",
                }
                result[name.value] = entry
                if name != ProviderName.OPENROUTER:
                    continue
                free = [m for m in models if m.free_eligible and re.fullmatch(r"[\w~./:-]+", m.id)]
                entry["zero_priced_free_models"] = [m.id for m in free]
                if not key.get_secret_value():
                    entry["smoke"] = "skipped_missing_credential"
                    continue
                auth = await client.get(
                    "https://openrouter.ai/api/v1/key", headers=provider.headers
                )
                entry["credential_http_status"] = auth.status_code
                if auth.status_code != 200:
                    continue
                entry["account_free_eligibility"] = "explicit_free_model_only"
                ledger = Path("data/readiness-smoke-attempted.json")
                if not smoke_enabled or not free or ledger.exists():
                    entry["smoke"] = "skipped_no_free_model_or_already_attempted"
                    continue
                # Write before calling: interruption cannot cause a second smoke request.
                ledger.parent.mkdir(exist_ok=True)
                try:
                    with ledger.open("x", encoding="utf-8") as record:  # noqa: ASYNC230 -- atomic one-time local safety ledger
                        record.write(json.dumps({"attempted_at": result["checked_at"]}))
                except FileExistsError:
                    entry["smoke"] = "skipped_already_attempted"
                    continue
                model = next((m.id for m in free if m.id == "openrouter/free"), free[0].id)
                response = await client.post(
                    provider.base + "/chat/completions",
                    headers=provider.headers,
                    json={
                        "model": model,
                        "max_tokens": 64,
                        "messages": [{"role": "user", "content": "Reply with the word ready."}],
                        "provider": {
                            "allow_fallbacks": False,
                            "max_price": {"prompt": 0, "completion": 0},
                        },
                    },
                )
                smoke: dict[str, object] = {
                    "model": model,
                    "http_status": response.status_code,
                    "max_output_tokens": 64,
                    "fallbacks": False,
                }
                if response.status_code == 200:
                    body = response.json()
                    smoke["nonempty_reply"] = bool(
                        body.get("choices", [{}])[0].get("message", {}).get("content")
                    )
                    usage = body.get("usage", {})
                    smoke["reported_usage"] = {
                        k: usage[k]
                        for k in ["prompt_tokens", "completion_tokens", "total_tokens", "cost"]
                        if k in usage
                    }
                entry["smoke"] = smoke
            except AdapterError as exc:
                result[name.value] = {"status": exc.code}
            except (httpx.HTTPError, ValueError, KeyError, IndexError):
                result[name.value] = {"status": "metadata_or_network_failure"}
    Path("docs/readiness-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Authorize one free-only 64-token OpenRouter smoke request",
    )
    args = parser.parse_args()
    try:
        asyncio.run(main(args.smoke))
    except Exception:  # noqa: BLE001 -- CLI must never expose secret-bearing validation tracebacks
        # Settings errors can contain input values; do not expose tracebacks.
        print('{"error":"readiness_configuration_or_local_check_failed"}')
        raise SystemExit(1) from None
