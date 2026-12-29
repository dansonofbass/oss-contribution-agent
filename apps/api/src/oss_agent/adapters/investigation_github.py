import asyncio
import base64
import hashlib
import json
import posixpath
import re
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

from oss_agent.adapters.journal import Journal, now
from oss_agent.errors import AdapterError
from oss_agent.investigation import Coverage, Source
from oss_agent.rate_limits import retry_seconds
from oss_agent.security import identifier, scrub, terms


@dataclass
class ReadResult:
    value: Any
    source: Source
    more: bool = False


class InvestigationGitHub:
    """Fixed origin, public-only, bounded GETs; never follows supplied links."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        journal: Journal,
        owner: str,
        run_id: str,
        token: str,
        budget: int,
        secrets: list[str],
    ) -> None:
        self.client, self.journal, self.owner, self.run_id = client, journal, owner, run_id
        self.budget, self.secrets = budget, secrets
        self.headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if token:
            self.headers["Authorization"] = "Bearer " + token
        self.sources: dict[str, Source] = {}
        self.public: set[str] = set()
        self.max_reads: int | None = None
        self.read_count = 0

    async def get(
        self, path: str, params: dict[str, Any] | None = None, optional: bool = False
    ) -> ReadResult:
        if not path.startswith(("/repos/", "/search/", "/users/")) or any(
            x in path for x in ["..", ":", "\\", "?", "#", "%"]
        ):
            raise AdapterError("unsafe_github_path")
        url = "https://api.github.com" + path
        key = url + json.dumps(params or {}, sort_keys=True)
        source_id = "gh:" + hashlib.sha256(key.encode()).hexdigest()[:24]
        cached = self.journal.cache_get(self.owner, key)
        fetched_at, value, more = now(), None, False
        coverage: Coverage = "complete"
        state = self.journal.provider_state(self.owner, "github")
        if state.get("auth_disabled"):
            raise AdapterError("github_auth_disabled")
        if state.get("retry_at", 0) > time.time():
            raise AdapterError("quota_exhausted", str(int(state["retry_at"] - time.time()) + 1))
        if cached and cached["expires"] > time.time():
            value, fetched_at = cached["body"]["value"], cached["fetched_at"]
            more = cached["body"].get("more", False)
            coverage = cached["body"].get("coverage", "complete")
        else:
            headers = dict(self.headers)
            if cached and cached["etag"]:
                headers["If-None-Match"] = cached["etag"]
            for attempt in range(2):
                if self.max_reads is not None and self.read_count >= self.max_reads:
                    raise AdapterError("advance_yield")
                self.read_count += 1
                self.journal.charge_request(self.owner, self.run_id, self.budget)
                try:
                    async with self.client.stream(
                        "GET", url, params=params, headers=headers, follow_redirects=False
                    ) as response:
                        status = response.status_code
                        if status == 304 and cached:
                            value, fetched_at = cached["body"]["value"], cached["fetched_at"]
                            more = cached["body"].get("more", False)
                            coverage = cached["body"].get("coverage", "complete")
                            self.journal.cache_set(
                                self.owner,
                                key,
                                cached["body"],
                                cached["etag"],
                                fetched_at=fetched_at,
                            )
                            break
                        if status == 429 or (
                            status == 403
                            and (
                                response.headers.get("retry-after")
                                or response.headers.get("x-ratelimit-remaining") == "0"
                            )
                        ):
                            try:
                                seconds = retry_seconds(response.headers.get("retry-after"))
                                reset = float(response.headers.get("x-ratelimit-reset", "0"))
                            except ValueError:
                                seconds, reset = 60, 0.0
                            retry_at = max(time.time() + seconds, reset)
                            self.journal.provider_state(
                                self.owner, "github", {"retry_at": retry_at}
                            )
                            raise AdapterError(
                                "quota_exhausted", str(int(retry_at - time.time()) + 1)
                            )
                        if status == 401:
                            self.journal.provider_state(
                                self.owner, "github", {"auth_disabled": True}
                            )
                            raise AdapterError("github_auth_disabled")
                        if status >= 500 and attempt == 0:
                            await asyncio.sleep(0.25)
                            continue
                        if status == 404 and optional:
                            coverage = "missing"
                            break
                        if status != 200:
                            if not optional:
                                raise AdapterError("github_unavailable")
                            coverage = "unavailable"
                            break
                        chunks, size = [], 0
                        async for chunk in response.aiter_bytes():
                            size += len(chunk)
                            if size > 4_000_000:
                                coverage = "truncated"
                                break
                            chunks.append(chunk)
                        if coverage == "truncated":
                            break
                        value = json.loads(b"".join(chunks))
                        if not isinstance(value, (dict, list)):
                            raise TypeError
                        if isinstance(value, dict) and value.get("private") is True:
                            raise AdapterError("non_public_repository")
                        value = scrub(value, self.secrets)
                        more = 'rel="next"' in response.headers.get("link", "")
                        safe_headers = {
                            k: response.headers[k]
                            for k in [
                                "x-ratelimit-remaining",
                                "x-ratelimit-reset",
                                "x-ratelimit-limit",
                                "x-ratelimit-resource",
                            ]
                            if k in response.headers
                        }
                        self.journal.provider_state(
                            self.owner, "github", {"reported": safe_headers, "checked_at": now()}
                        )
                        self.journal.cache_set(
                            self.owner,
                            key,
                            {"value": value, "more": more, "coverage": coverage},
                            response.headers.get("etag"),
                        )
                        break
                except (httpx.HTTPError, ValueError, TypeError):
                    if attempt == 0:
                        await asyncio.sleep(0.25)
                        continue
                    if not optional:
                        raise AdapterError("github_unavailable") from None
                    coverage = "unavailable"
        if value is None and coverage in {"missing", "unavailable", "truncated"}:
            self.journal.cache_set(
                self.owner, key, {"value": None, "more": more, "coverage": coverage}, ttl=300
            )
        if more:
            coverage = "bounded"
        source = Source(
            id=source_id,
            source_url=str(httpx.URL(url, params=params)),
            fetched_at=fetched_at,
            checked_at=now(),
            kind=path.split("/")[-1],
            coverage=coverage,
            excerpt=json.dumps(value, ensure_ascii=False)[:2000] if value is not None else "",
            record_id=str(value.get("id")) if isinstance(value, dict) and "id" in value else None,
            excerpt_truncated=value is not None
            and len(json.dumps(value, ensure_ascii=False)) > 2000,
        )
        self.sources[source.id] = source
        return ReadResult(value=value, source=source, more=more)

    async def repository(self, name: str, optional: bool = False) -> ReadResult:
        identifier(name, repository=True)
        result = await self.get("/repos/" + name, optional=optional)
        if result.value is not None:
            if not isinstance(result.value, dict) or result.value.get("private") is not False:
                raise AdapterError("public_visibility_unknown")
            self.public.add(name)
        return result

    async def repo_get(
        self, name: str, endpoint: str, params: dict[str, Any] | None = None, optional: bool = True
    ) -> ReadResult:
        if name not in self.public:
            await self.repository(name)
        return await self.get(f"/repos/{name}/{endpoint}", params, optional)

    async def search(
        self, kind: str, queries: list[str], pages: int
    ) -> tuple[list[dict[str, Any]], list[str]]:
        found: dict[int, dict[str, Any]] = {}
        caveats = []
        for query in queries:
            for page in range(1, pages + 1):
                result = await self.get(
                    f"/search/{kind}",
                    {"q": query, "per_page": 20, "page": page, "sort": "updated"},
                    optional=True,
                )
                if result.value is None:
                    caveats.append(
                        f"{kind} query inaccessible, invalid or truncated; skipped with incomplete coverage"
                    )
                    break
                if not isinstance(result.value, dict) or not isinstance(
                    result.value.get("items"), list
                ):
                    raise AdapterError("invalid_github_search")
                if result.value.get("incomplete_results"):
                    caveats.append(f"{kind} search incomplete according to GitHub")
                for item in result.value["items"]:
                    if isinstance(item, dict) and isinstance(item.get("id"), int):
                        found[item["id"]] = item
                if not result.more:
                    break
                if page == pages:
                    caveats.append(f"{kind} pagination stopped at configured page limit")
        return list(found.values()), caveats

    async def sequence(
        self, name: str, endpoint: str, pages: int = 1, params: dict[str, Any] | None = None
    ) -> tuple[list[dict[str, Any]], bool, list[str]]:
        rows: list[dict[str, Any]] = []
        ids: list[str] = []
        complete = True
        for page in range(1, pages + 1):
            result = await self.repo_get(
                name, endpoint, {**(params or {}), "per_page": 30, "page": page}
            )
            ids.append(result.source.id)
            if not isinstance(result.value, list):
                complete = False
                break
            for row in result.value:
                if not isinstance(row, dict):
                    complete = False
                    continue
                if isinstance(row.get("id"), int):
                    record_id = str(row["id"])
                    record = result.source.model_copy(deep=True)
                    record.id += ":" + record_id
                    record.record_id = record_id
                    text = json.dumps(row, ensure_ascii=False)
                    record.excerpt, record.excerpt_truncated = text[:8000], len(text) > 8000
                    if "/comments" in endpoint:
                        number = endpoint.split("/")[1]
                        record.source_url = (
                            f"https://github.com/{name}/issues/{number}#issuecomment-{record_id}"
                        )
                    self.sources[record.id] = record
                    row["_evidence_id"] = record.id
                    ids.append(record.id)
                rows.append(row)
            if result.source.coverage != "complete":
                complete = False
            if not result.more:
                break
        return rows, complete, ids

    async def documents(self, name: str) -> dict[str, Any]:
        try:
            repo = await self.repository(name, optional=True)
        except AdapterError as exc:
            if exc.code not in {"non_public_repository", "public_visibility_unknown"}:
                raise
            return {"files": [], "complete": False, "evidence_ids": [], "visibility": "unavailable"}
        if repo.value is None:
            return {
                "files": [],
                "complete": repo.source.coverage == "missing",
                "missing": True,
                "evidence_ids": [repo.source.id],
            }
        branch = repo.value.get("default_branch", "")
        # Branch names are sent as a query value, never interpolated into a URL.
        commits = await self.repo_get(name, "commits", {"sha": branch, "per_page": 1})
        if not isinstance(commits.value, list) or not commits.value:
            return {"files": [], "complete": False, "evidence_ids": [commits.source.id]}
        sha = commits.value[0].get("sha", "")
        if not re.fullmatch(r"[a-f0-9]{40,64}", sha):
            return {"files": [], "complete": False, "evidence_ids": [commits.source.id]}
        tree = await self.repo_get(name, f"git/trees/{sha}", {"recursive": "1"})
        if not isinstance(tree.value, dict) or not isinstance(tree.value.get("tree"), list):
            return {"files": [], "complete": False, "evidence_ids": [tree.source.id]}
        paths = []
        policy_names = re.compile(
            r"(?i)(^|/)(contributing|readme|governance|agents|cla|dco|code_of_conduct|security|ai_policy|ai-policy|license)(\.[\w.-]+)?$"
        )
        for row in tree.value["tree"]:
            path = row.get("path", "")
            if (
                row.get("type") == "blob"
                and row.get("mode") != "120000"
                and (
                    policy_names.search(path)
                    or path.startswith(
                        (
                            ".github/ISSUE_TEMPLATE/",
                            ".github/PULL_REQUEST_TEMPLATE",
                            ".github/workflows/",
                        )
                    )
                )
                and len(path) < 200
                and not any(x in path for x in ["..", ":", "\\", "%", "?", "#"])
            ):
                paths.append((path, row.get("sha")))
        paths.sort(
            key=lambda pair: (
                0 if "contributing" in pair[0].lower() or "agents" in pair[0].lower() else 1,
                len(pair[0]),
                pair[0],
            )
        )
        files, ids = [], [repo.source.id, commits.source.id, tree.source.id]
        complete = not tree.value.get("truncated", False) and len(paths) <= 16
        selected_paths = paths[:16]
        allowed_paths = {
            row["path"]: row.get("sha")
            for row in tree.value["tree"]
            if row.get("type") == "blob" and row.get("mode") != "120000"
        }
        followed_links: list[str] = []
        initial_paths = {p for p, _ in selected_paths}
        for path, blob_sha in selected_paths:
            # Reject unusual encodings rather than following untrusted paths/links.
            if quote(path, safe="/._-") != path:
                complete = False
                continue
            content = await self.repo_get(name, "contents/" + path, {"ref": sha})
            ids.append(content.source.id)
            if (
                not isinstance(content.value, dict)
                or content.value.get("encoding") != "base64"
                or content.value.get("type") not in {None, "file"}
            ):
                complete = False
                continue
            try:
                text = base64.b64decode(content.value.get("content", "")).decode("utf-8")
            except (ValueError, UnicodeError):
                complete = False
                continue
            if len(text) > 20000:
                complete = False
                text = text[:20000]
                content.source.coverage = "truncated"
            text = scrub(text, self.secrets)
            content.source.source_url = f"https://github.com/{name}/blob/{sha}/{path}"
            content.source.sha, content.source.path = sha, path
            content.source.kind, content.source.excerpt = "policy_file", text
            content.source.excerpt_truncated = content.source.coverage == "truncated"
            content.source.line_start, content.source.line_end = 1, len(text.splitlines())
            files.append(
                {"path": path, "sha": blob_sha, "text": text, "evidence_id": content.source.id}
            )
            # One-hop policy links only, pinned to this verified public repository.
            if path not in initial_paths:
                continue
            for href in re.findall(r"\]\(([^\s)]+)\)", text):
                href = href.split("#", 1)[0]
                if not href:
                    continue
                if href.startswith("https://github.com/" + name + "/blob/"):
                    tail = href.split("/blob/", 1)[1].split("/", 1)
                    if len(tail) != 2 or tail[0] not in {sha, branch}:
                        continue
                    target = tail[1]
                elif ":" not in href and not href.startswith("/"):
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(path), href))
                else:
                    continue
                if target not in allowed_paths or not target.lower().endswith(
                    (".md", ".rst", ".txt")
                ):
                    continue
                if target not in {p for p, _ in selected_paths}:
                    if len(selected_paths) >= 20:
                        complete = False
                        continue
                    selected_paths.append((target, allowed_paths[target]))
                followed_links.append(href)
        return {
            "sha": sha,
            "files": files,
            "complete": complete,
            "evidence_ids": ids,
            "followed_links": followed_links,
            "tree_paths": [row.get("path", "") for row in tree.value["tree"][:5000]],
        }

    async def related_search(
        self, name: str, number: int, title: str
    ) -> tuple[list[dict[str, Any]], bool, list[str]]:
        rows, ids, complete = {}, [], True
        queries = [f"repo:{name} is:pr {number}", f"repo:{name} is:pr {terms(title, 4)}"]
        synonyms = {
            "docs": "documentation",
            "documentation": "docs",
            "bug": "fix",
            "crash": "error",
            "typo": "spelling",
        }
        for word, synonym in synonyms.items():
            if re.search(r"\b" + word + r"\b", title, re.IGNORECASE):
                queries.append(f"repo:{name} is:pr {synonym} {terms(title, 2)}")
                break
        for query in queries:
            result = await self.get(
                "/search/issues", {"q": query, "per_page": 20, "page": 1}, optional=True
            )
            ids.append(result.source.id)
            if not isinstance(result.value, dict) or not isinstance(
                result.value.get("items"), list
            ):
                complete = False
                continue
            if result.more or result.value.get("incomplete_results"):
                complete = False
            for row in result.value["items"]:
                if row.get("number"):
                    rows[row["number"]] = row
        return list(rows.values())[:10], complete and len(rows) <= 10, ids
