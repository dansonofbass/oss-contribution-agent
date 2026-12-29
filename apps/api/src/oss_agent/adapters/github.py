import re
from datetime import UTC, datetime

import httpx
from pydantic import SecretStr

from oss_agent.adapters.http import request_json
from oss_agent.domain import Candidate, Evidence, Profile
from oss_agent.errors import AdapterError


def query_for(profile: Profile) -> str:
    # User text cannot introduce GitHub qualifiers, quotes or boolean operators.
    words = re.findall(r"[a-z0-9]+", profile.request.lower())[:12]
    words = [w for w in words if w not in {"or", "and", "not"}]
    return " ".join(words) + f' language:"{profile.language}" is:issue is:open is:public'


class GitHubReader:
    """Fixed-origin GET-only adapter. One bounded search page; no host shell."""

    def __init__(self, client: httpx.AsyncClient, token: SecretStr | None = None) -> None:
        self.client = client
        self.headers = {"Accept": "application/vnd.github+json"}
        if token and token.get_secret_value():
            self.headers["Authorization"] = f"Bearer {token.get_secret_value()}"

    async def test(self) -> None:
        await request_json(
            self.client, "GET", "https://api.github.com/rate_limit", headers=self.headers
        )

    async def search(self, profile: Profile) -> tuple[list[Candidate], list[str]]:
        data = await request_json(
            self.client,
            "GET",
            "https://api.github.com/search/issues",
            headers=self.headers,
            params={"q": query_for(profile), "per_page": 20, "page": 1},
        )
        candidates: dict[int, Candidate] = {}
        try:
            for item in data["items"]:
                if "pull_request" in item or item.get("state") != "open":
                    continue
                url = str(item["html_url"])
                if not re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/issues/\d+", url):
                    raise ValueError
                issue_id = int(item["id"])
                candidates[issue_id] = Candidate(
                    issue_id=issue_id,
                    title=item["title"],
                    url=url,
                    gate="BLOCKED" if item.get("assignees") else "NEEDS_REVIEW",
                    unknowns=[
                        "Repository policy, license, claims, related PRs and community unchecked"
                    ],
                    evidence=Evidence(
                        id=f"github:issue:{issue_id}",
                        source_url=url,
                        fetched_at=datetime.now(UTC),
                        record_id=issue_id,
                    ),
                )
        except (KeyError, TypeError, ValueError):
            raise AdapterError("invalid_upstream_response") from None
        caveats = ["Search-only coverage; at most 20 results; no contribution clearance"]
        if data.get("incomplete_results"):
            caveats.append("GitHub reported incomplete search results")
        return list(candidates.values()), caveats
