"""Secret-safe review of tracked/index/history text. Never displays matches/values.

Existing .env is read only to compare locally, never copied or sent to a provider.
Run from repository root after an explicit allowlisted stage operation.
"""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from dotenv import dotenv_values


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", default="data/final-env-baseline.private")
    args = parser.parse_args()
    values = dotenv_values(".env") if Path(".env").exists() else {}
    secrets = [
        str(v).encode()
        for k, v in values.items()
        if v and k.endswith(("_KEY", "_TOKEN", "_SECRET")) and len(str(v)) >= 12
    ]
    patterns = [
        re.compile(rb"gh[pousr]_[A-Za-z0-9]{30,}"),
        re.compile(rb"github_pat_[A-Za-z0-9_]{40,}"),
        re.compile(rb"sk-(?:or-v1-)?[A-Za-z0-9]{32,}"),
        re.compile(rb"AIza[A-Za-z0-9_-]{30,}"),
        re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ]
    findings = []
    count = 0
    files = git("ls-files", "-z").decode().split("\0")
    for name in filter(None, files):
        if (
            name == ".env"
            or name.startswith("data/")
            or (".env" in Path(name).name and not name.endswith(".example"))
        ):
            findings.append({"path": name, "reason": "forbidden_tracked_path"})
            continue
        data = git("show", ":" + name)
        count += 1
        if any(value in data for value in secrets) or any(p.search(data) for p in patterns):
            findings.append({"path": name, "reason": "credential_or_token_pattern"})
    blobs = git("rev-list", "--objects", "--all").decode().splitlines()
    history_count = 0
    for line in blobs:
        oid = line.split(" ", 1)[0]
        if git("cat-file", "-t", oid).strip() != b"blob":
            continue
        data = git("cat-file", "blob", oid)
        history_count += 1
        if any(value in data for value in secrets) or any(p.search(data) for p in patterns):
            findings.append(
                {
                    "path": line.split(" ", 1)[1] if " " in line else "[historical blob]",
                    "reason": "historical_credential_pattern",
                }
            )
    baseline = Path(args.baseline)
    built_count = 0
    for path in Path("apps/web/.next").rglob("*"):
        if path.is_file() and path.suffix in {".js", ".json", ".html", ".css", ".map"}:
            data = path.read_bytes()
            built_count += 1
            if any(value in data for value in secrets) or any(p.search(data) for p in patterns):
                findings.append({"path": str(path), "reason": "built_credential_pattern"})
    unchanged = (
        baseline.exists()
        and hashlib.sha256(Path(".env").read_bytes()).hexdigest() == baseline.read_text().strip()
    )
    result = {
        "tracked_files_scanned": count,
        "history_blobs_scanned": history_count,
        "built_files_scanned": built_count,
        "findings": findings,
        "env_unchanged": unchanged,
        "no_secret_values_disclosed": True,
    }
    print(json.dumps(result, indent=2))
    Path("data/publication-scan.json").write_text(json.dumps(result, indent=2) + "\n")
    if findings or not unchanged:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
