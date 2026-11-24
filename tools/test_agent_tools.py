"""MCP tools and the allowlisted test-suite runner for the CI agent."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[1]
LOG_TAIL_BYTES = 8_000
SECRET_ENV_VARS = ("LLM_API_KEY", "CI_JOB_TOKEN", "CI_REGISTRY_PASSWORD", "CI_DEPLOY_PASSWORD")


@dataclass(frozen=True)
class Suite:
    name: str
    description: str
    paths: tuple[str, ...]
    cwd: str
    commands: tuple[tuple[str, ...], ...]
    timeout_seconds: int = 300


def _web_test_commands() -> tuple[tuple[str, ...], ...]:
    commands: list[tuple[str, ...]] = []
    playwright_install = [sys.executable, "-m", "playwright", "install"]
    if sys.platform.startswith("linux"):
        commands.extend(
            [
                ("apt-get", "update"),
                ("apt-get", "install", "-y", "--no-install-recommends", "libatomic1"),
            ]
        )
        playwright_install.append("--with-deps")
    commands.extend(
        [
            (
                sys.executable,
                "-m",
                "pip",
                "install",
                "-r",
                "web/requirements-test.txt",
            ),
            (*playwright_install, "chromium"),
            (sys.executable, "-m", "pytest", "web/tests", "-v"),
        ]
    )
    return tuple(commands)


def _firmware_test_commands() -> tuple[tuple[str, ...], ...]:
    commands: list[tuple[str, ...]] = []
    if sys.platform.startswith("linux"):
        commands.extend(
            [
                ("apt-get", "update"),
                (
                    "apt-get",
                    "install",
                    "-y",
                    "--no-install-recommends",
                    "build-essential",
                    "cmake",
                    "ninja-build",
                ),
            ]
        )
    commands.extend(
        [
            ("cmake", "--preset", "HostTest"),
            ("cmake", "--build", "--preset", "host-test"),
            ("ctest", "--test-dir", "build/HostTest", "--output-on-failure"),
        ]
    )
    return tuple(commands)


SUITES: tuple[Suite, ...] = (
    Suite(
        name="web",
        description="Web application unit, integration and Playwright end-to-end tests.",
        paths=("web/**",),
        cwd=".",
        commands=_web_test_commands(),
        timeout_seconds=600,
    ),
    Suite(
        name="firmware-host",
        description="Native host-side firmware tests; does not require a Pico or J-Link.",
        paths=("firmware/**", "firmware-min/**"),
        cwd="firmware",
        commands=_firmware_test_commands(),
        timeout_seconds=600,
    ),
    Suite(
        name="agent-tests",
        description="Unit and MCP protocol tests for the CI test-selection agent.",
        paths=(
            "tools/test_agent.py",
            "tools/test_agent_tools.py",
            "tools/requirements-agent.txt",
            "tools/tests/**",
        ),
        cwd=".",
        commands=((sys.executable, "-m", "pytest", "tools/tests", "-v"),),
        timeout_seconds=300,
    ),
)

SUITES_BY_NAME = {suite.name: suite for suite in SUITES}

mcp = FastMCP("smart-ci-test-agent", log_level="WARNING")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _run_git(args: list[str]) -> bytes:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        timeout=30,
    )
    return result.stdout


def _valid_sha(value: str | None) -> bool:
    return bool(value and re.fullmatch(r"[0-9a-fA-F]{40,64}", value))


def get_changed_files() -> list[str]:
    """Return paths changed by this push, using GitLab's before/after commit SHAs."""
    after = os.environ.get("CI_COMMIT_SHA")
    if not _valid_sha(after):
        after = "HEAD"

    before = os.environ.get("CI_COMMIT_BEFORE_SHA")
    if _valid_sha(before) and set(before) != {"0"}:
        output = _run_git(["diff", "--name-only", "-z", before, after])
    elif os.environ.get("CI_PIPELINE_SOURCE") == "push":
        default_branch = os.environ.get("CI_DEFAULT_BRANCH", "main")
        if not re.fullmatch(r"[A-Za-z0-9._/-]+", default_branch):
            raise ValueError("invalid default branch name")
        base_ref = f"refs/remotes/origin/{default_branch}"
        try:
            _run_git(["rev-parse", "--verify", base_ref])
            output = _run_git(["diff", "--name-only", "-z", f"{base_ref}...{after}"])
        except subprocess.CalledProcessError:
            output = _run_git(["show", "--format=", "--name-only", "-z", after])
    else:
        try:
            output = _run_git(["diff", "--name-only", "-z", "HEAD^", after])
        except subprocess.CalledProcessError:
            output = _run_git(["show", "--format=", "--name-only", "-z", after])

    return [path.decode("utf-8", errors="surrogateescape") for path in output.split(b"\0") if path]


@dataclass
class SuiteResult:
    run_id: str
    suite: str
    status: str
    returncode: int
    duration_seconds: float
    log_tail: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "suite": self.suite,
            "status": self.status,
            "returncode": self.returncode,
            "duration_seconds": round(self.duration_seconds, 2),
            "log_tail": self.log_tail,
        }


class SuiteRunner:
    """Executes only the fixed command vectors registered in SUITES."""

    def __init__(self) -> None:
        self.results: dict[str, SuiteResult] = {}

    def run(self, suite_name: str) -> dict[str, Any]:
        suite = SUITES_BY_NAME.get(suite_name)
        if suite is None:
            raise ValueError(f"unknown test suite: {suite_name}")

        run_id = str(uuid.uuid4())
        started = time.monotonic()
        deadline = started + suite.timeout_seconds
        logs: list[str] = []
        returncode = 0

        env = os.environ.copy()
        for secret_name in SECRET_ENV_VARS:
            env.pop(secret_name, None)

        for command in suite.commands:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                returncode = 124
                logs.append(f"Suite timed out after {suite.timeout_seconds} seconds.")
                break

            logs.append(f"$ {' '.join(command)}")
            try:
                with tempfile.TemporaryFile() as output:
                    try:
                        completed = subprocess.run(
                            command,
                            cwd=ROOT / suite.cwd,
                            env=env,
                            stdout=output,
                            stderr=subprocess.STDOUT,
                            timeout=remaining,
                            check=False,
                        )
                        returncode = completed.returncode
                    except subprocess.TimeoutExpired:
                        returncode = 124
                        logs.append(f"Suite timed out after {suite.timeout_seconds} seconds.")
                    except OSError as exc:
                        returncode = 127
                        logs.append(f"Could not start allowlisted command: {exc}")
                    output.seek(max(0, output.tell() - LOG_TAIL_BYTES))
                    output_log = output.read().decode("utf-8", errors="replace")
                    if output_log:
                        logs.append(output_log)
            except OSError as exc:
                returncode = 127
                logs.append(f"Could not capture allowlisted command output: {exc}")

            if returncode != 0:
                break

        result = SuiteResult(
            run_id=run_id,
            suite=suite_name,
            status="passed" if returncode == 0 else "failed",
            returncode=returncode,
            duration_seconds=time.monotonic() - started,
            log_tail="\n".join(logs)[-LOG_TAIL_BYTES:],
        )
        self.results[run_id] = result
        return result.as_dict()

    def read(self, run_id: str) -> dict[str, Any]:
        result = self.results.get(run_id)
        if result is None:
            raise ValueError(f"unknown test run: {run_id}")
        return result.as_dict()


_runner = SuiteRunner()


@mcp.tool()
def changed_files() -> str:
    """List file paths changed by this push (read-only Git diff)."""
    return _json(get_changed_files())


@mcp.tool()
def list_suites() -> str:
    """List the allowed test suites and the paths each suite covers."""
    return _json(
        [
            {
                "name": suite.name,
                "description": suite.description,
                "paths": list(suite.paths),
            }
            for suite in SUITES
        ]
    )


@mcp.tool()
def run_suite(suite_name: str) -> str:
    """Run one named suite from list_suites; arbitrary commands are not accepted."""
    return _json(_runner.run(suite_name))


@mcp.tool()
def read_result(run_id: str) -> str:
    """Read the status and bounded log tail for a run_suite result."""
    return _json(_runner.read(run_id))


if __name__ == "__main__":
    mcp.run()
