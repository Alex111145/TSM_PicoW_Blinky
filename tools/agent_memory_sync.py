from __future__ import annotations

import os
from pathlib import Path

from tools import agent_memory

ROOT = Path(__file__).resolve().parents[1]
RECORD_FILE = ROOT / "test-results" / "ci-agent" / "record.json"


def sync(record_file: Path = RECORD_FILE, env: dict[str, str] | None = None) -> int:
    env = dict(os.environ) if env is None else env
    url = agent_memory.shared_url(env)
    token = env.get("CI_JOB_TOKEN")
    if not url or not token:
        print("Shared memory not configured; nothing to sync", flush=True)
        return 0
    records = agent_memory.load(record_file)
    if not records:
        print("No agent record to sync", flush=True)
        return 0
    try:
        remote = agent_memory.download(url, token)
        merged = agent_memory.merge(remote, records)
        agent_memory.upload(url, token, merged)
    except Exception as exc:
        print(f"Shared memory not saved ({type(exc).__name__})", flush=True)
        return 1
    print(f"Shared memory saved: {len(merged)} records ({len(records)} new)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(sync())
