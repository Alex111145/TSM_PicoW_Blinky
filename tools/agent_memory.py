from __future__ import annotations

import json
import os
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping

MAX_RECORDS = 200
PACKAGE_NAME = "ci-agent-memory"
PACKAGE_VERSION = "1.0.0"
PACKAGE_FILE = "memory.json"
HTTP_TIMEOUT = 20
WINDOW = 20
OFTEN_FAILS_MIN = 2
OFTEN_FAILS_RATIO = 0.3


def area(path: str) -> str:
    parts = path.split("/")[:-1]
    return "/".join(parts[:2]) if parts else "."


def areas(paths: Iterable[str]) -> set[str]:
    return {area(path) for path in paths}


def load(memory_file: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(memory_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [record for record in data if _valid_record(record)]


def _valid_record(record: Any) -> bool:
    return (
        isinstance(record, dict)
        and isinstance(record.get("changed"), list)
        and isinstance(record.get("results"), dict)
        and isinstance(record.get("skipped", []), list)
    )


def save(memory_file: Path, records: list[dict[str, Any]]) -> None:
    memory_file.parent.mkdir(parents=True, exist_ok=True)
    kept = records[-MAX_RECORDS:]
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=memory_file.parent, delete=False, suffix=".tmp"
    ) as handle:
        json.dump(kept, handle, ensure_ascii=False, indent=1)
        temp_name = handle.name
    os.replace(temp_name, memory_file)


def make_record(
    sha: str | None,
    branch: str | None,
    default_branch: str | None,
    changed: list[str],
    results: dict[str, dict[str, Any]],
    suite_names: Iterable[str],
    fallback: bool,
    reruns: dict[str, str] | None = None,
) -> dict[str, Any]:
    return {
        "id": uuid.uuid4().hex,
        "sha": sha or "",
        "branch": branch or "",
        "main": bool(default_branch) and branch == default_branch,
        "time": int(time.time()),
        "changed": sorted(changed),
        "results": {
            name: {
                "status": result.get("status", "unknown"),
                "duration_seconds": result.get("duration_seconds", 0),
            }
            for name, result in results.items()
        },
        "reruns": dict(reruns or {}),
        "skipped": sorted(set(suite_names) - results.keys()),
        "fallback": fallback,
    }


def record_run(memory_file: Path, record: dict[str, Any]) -> None:
    records = load(memory_file)
    records.append(record)
    save(memory_file, records)


def _record_key(record: dict[str, Any]) -> str:
    return record.get("id") or json.dumps(record, sort_keys=True)


def merge(*groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: dict[str, dict[str, Any]] = {}
    for group in groups:
        for record in group:
            if _valid_record(record):
                unique.setdefault(_record_key(record), record)
    ordered = sorted(unique.values(), key=lambda record: record.get("time", 0))
    return ordered[-MAX_RECORDS:]


def shared_url(env: Mapping[str, str]) -> str | None:
    api = env.get("CI_API_V4_URL")
    project = env.get("CI_PROJECT_ID")
    if not api or not project or not project.isdigit():
        return None
    return (
        f"{api.rstrip('/')}/projects/{project}/packages/generic/"
        f"{PACKAGE_NAME}/{PACKAGE_VERSION}/{PACKAGE_FILE}"
    )


def download(url: str, token: str, opener: Callable[..., Any] = urllib.request.urlopen) -> list[dict[str, Any]]:
    request = urllib.request.Request(url, headers={"JOB-TOKEN": token}, method="GET")
    try:
        with opener(request, timeout=HTTP_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return []
        raise
    if not isinstance(data, list):
        raise ValueError("shared memory is not a list")
    return [record for record in data if _valid_record(record)]


def upload(
    url: str,
    token: str,
    records: list[dict[str, Any]],
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> None:
    body = json.dumps(records[-MAX_RECORDS:], ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"JOB-TOKEN": token, "Content-Type": "application/octet-stream"},
        method="PUT",
    )
    with opener(request, timeout=HTTP_TIMEOUT) as response:
        if response.status not in {200, 201}:
            raise RuntimeError(f"upload returned HTTP {response.status}")


def _failed(record: dict[str, Any], suite: str) -> bool:
    return record["results"].get(suite, {}).get("status") == "failed"


def lessons(
    records: list[dict[str, Any]],
    changed: list[str],
    suite_names: Iterable[str],
) -> list[dict[str, Any]]:
    current = areas(changed)
    if not current:
        return []
    related = [record for record in records if areas(record["changed"]) & current]
    recent = related[-WINDOW:]
    found: list[dict[str, Any]] = []

    for suite in sorted(suite_names):
        runs = [record for record in recent if suite in record["results"]]
        fails = [record for record in runs if _failed(record, suite)]
        if len(fails) >= OFTEN_FAILS_MIN and len(fails) / len(runs) >= OFTEN_FAILS_RATIO:
            found.append(
                {
                    "suite": suite,
                    "kind": "often_fails",
                    "action": "add",
                    "evidence": f"failed in {len(fails)} of the last {len(runs)} runs that touched these folders",
                }
            )
            continue

        missed = _missed_failures(records, current, suite)
        if missed:
            found.append(
                {
                    "suite": suite,
                    "kind": "missed_failure",
                    "action": "add",
                    "evidence": f"skipped on a feature branch and then failed on the default branch {missed} time(s)",
                }
            )

    for suite in sorted(suite_names):
        flaky = sum(
            1
            for record in records
            if record.get("reruns", {}).get(suite) == "passed"
        ) + _same_commit_flips(records, suite)
        if flaky:
            found.append(
                {
                    "suite": suite,
                    "kind": "flaky",
                    "action": "rerun",
                    "evidence": f"failed and then passed on the same commit {flaky} time(s)",
                }
            )
    return found


def _missed_failures(records: list[dict[str, Any]], current: set[str], suite: str) -> int:
    count = 0
    skipped_areas: set[str] = set()
    for record in records:
        if not record.get("main"):
            if suite in record.get("skipped", []):
                skipped_areas |= areas(record["changed"]) & current
            continue
        if _failed(record, suite) and areas(record["changed"]) & skipped_areas:
            count += 1
            skipped_areas = set()
    return count


def _same_commit_flips(records: list[dict[str, Any]], suite: str) -> int:
    statuses: dict[str, set[str]] = {}
    for record in records:
        sha = record.get("sha")
        status = record["results"].get(suite, {}).get("status")
        if sha and status in {"passed", "failed"}:
            statuses.setdefault(sha, set()).add(status)
    return sum(1 for seen in statuses.values() if seen == {"passed", "failed"})


def suites_to_add(found: list[dict[str, Any]]) -> set[str]:
    return {lesson["suite"] for lesson in found if lesson["action"] == "add"}


def suites_to_rerun(found: list[dict[str, Any]]) -> set[str]:
    return {lesson["suite"] for lesson in found if lesson["action"] == "rerun"}


def describe(found: list[dict[str, Any]]) -> list[str]:
    return [f"{lesson['suite']}: {lesson['kind']} ({lesson['evidence']})" for lesson in found]
