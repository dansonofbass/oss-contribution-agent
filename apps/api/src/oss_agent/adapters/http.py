from collections.abc import Callable
from typing import Any

import httpx

from oss_agent.errors import AdapterError


async def request_json(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    metadata: Callable[[dict[str, str]], None] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    try:
        response = await client.request(method, url, follow_redirects=False, **kwargs)
    except httpx.HTTPError:
        raise AdapterError("upstream_unavailable") from None
    if metadata:
        metadata(
            {
                k: v
                for k, v in response.headers.items()
                if k.startswith(("x-ratelimit-", "ratelimit-")) or k == "retry-after"
            }
        )
    if response.status_code in (401, 403):
        raise AdapterError("auth_or_permission_denied")
    if response.status_code == 429:
        raise AdapterError("quota_exhausted", response.headers.get("retry-after"))
    if not 200 <= response.status_code < 300:
        raise AdapterError("upstream_unavailable")
    try:
        data = response.json()
        if not isinstance(data, dict):
            raise TypeError
        return data
    except (ValueError, TypeError):
        raise AdapterError("invalid_upstream_response") from None
