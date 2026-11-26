"""LLM-driven CI test selection with bounded MCP tools and safe fallback."""

from __future__ import annotations

import asyncio
import itertools
import json
import os
import sys
import urllib.request
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from typing import Any, Protocol

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from tools import agent_memory
from tools.test_agent_tools import (
    ARTIFACT_DIR,
    MEMORY_FILE_NAME,
    ROOT,
    SUITES,
    SuiteRunner,
    get_changed_files,
    path_matches,
)

MAX_STEPS = 12
SYSTEM_PROMPT = """You are a CI test-selection agent. Choose the smallest safe set of suites
affected by the changed file paths. Use changed_files and list_suites before deciding.
Run only named suites using run_suite, then inspect every run with read_result.
Never suggest shell commands, code edits, or tools other than the provided ones.
Lessons from read_memory describe past runs: treat them as advice to add suites, never
as a reason to skip a suite that the changed paths require.
If changes are ambiguous, select all suites. Finish with a concise explanation of why
each selected suite is relevant and summarize the results. Do not claim a suite passed
unless read_result confirms it. If a tool returns an error, inspect it and correct the
call or retry within the step limit."""
USER_PROMPT = "Inspect this push and select and run the relevant test suites."
ALLOWED_TOOLS = {"changed_files", "list_suites", "run_suite", "read_result", "read_memory"}
_FAKE_CALL_IDS = itertools.count(1)
MCP_ENV_VARS = (
    "PATH",
    "HOME",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "CI_COMMIT_SHA",
    "CI_COMMIT_BEFORE_SHA",
    "CI_PIPELINE_SOURCE",
    "CI_DEFAULT_BRANCH",
    "CI_COMMIT_BRANCH",
)


class ToolClient(Protocol):
    def definitions(self) -> list[dict[str, Any]]: ...

    async def call(self, name: str, arguments: dict[str, Any]) -> str: ...


class AskFunction(Protocol):
    def __call__(
        self, settings: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> dict[str, Any]: ...


class McpTools:
    """Starts the local MCP server and exposes its tools to an OpenAI-compatible LLM."""

    def __init__(self) -> None:
        self.session: ClientSession | None = None
        self._tools: list[Any] = []

    async def start(self, stack: AsyncExitStack) -> None:
        tool_env = {
            name: value
            for name in MCP_ENV_VARS
            if (value := os.environ.get(name)) is not None
        }
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "tools.test_agent_tools"],
            cwd=str(ROOT),
            env=tool_env,
        )
        read, write = await stack.enter_async_context(stdio_client(params))
        self.session = await stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        self._tools = (await self.session.list_tools()).tools

    def definitions(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.inputSchema,
                },
            }
            for tool in self._tools
        ]

    async def call(self, name: str, arguments: dict[str, Any]) -> str:
        if self.session is None:
            return json.dumps({"error": "MCP session has not been started"})
        try:
            result = await self.session.call_tool(name, arguments)
            text = "\n".join(
                item.text for item in result.content if getattr(item, "text", None)
            )
        except Exception as exc:
            return json.dumps({"error": f"{type(exc).__name__}: {exc}"})
        if result.isError:
            return json.dumps({"error": text or f"MCP tool {name} failed"})
        return text


def _tool_error(content: str) -> str | None:
    try:
        payload = json.loads(content)
    except json.JSONDecodeError:
        return None
    if isinstance(payload, dict) and isinstance(payload.get("error"), str):
        return payload["error"]
    return None


def ask_llm(
    settings: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]]
) -> dict[str, Any]:
    api_key = settings["api_key"]
    if not api_key:
        raise RuntimeError("LLM_API_KEY is not configured")

    request_body = {
        "model": settings["model"],
        "temperature": 0,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
    }
    request = urllib.request.Request(
        f"{settings['base_url'].rstrip('/')}/chat/completions",
        data=json.dumps(request_body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings["timeout"]) as response:
            payload = json.load(response)
    except Exception as exc:
        raise RuntimeError(f"LLM request failed ({type(exc).__name__})") from exc

    try:
        return payload["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("LLM response has no chat message") from exc


class FakeLLM:
    """Deterministic, key-free LLM substitute used by tests and optional local runs."""

    def __init__(self) -> None:
        self.reason = ""

    def __call__(
        self, settings: dict[str, Any], messages: list[dict[str, Any]], _tools: list[dict[str, Any]]
    ) -> dict[str, Any]:
        _ = _tools
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        seen = {message.get("name") for message in tool_messages}

        if "changed_files" not in seen or "list_suites" not in seen:
            calls = []
            if "changed_files" not in seen:
                calls.append(_tool_call("changed_files", {}))
            if "list_suites" not in seen:
                calls.append(_tool_call("list_suites", {}))
            return {"tool_calls": calls}

        if "run_suite" not in seen:
            changed = _tool_value(tool_messages, "changed_files")
            suites = _tool_value(tool_messages, "list_suites")
            selected = sorted(
                _required_suites(
                    changed,
                    suites,
                    branch=settings.get("branch"),
                    default_branch=settings.get("default_branch"),
                )
            )
            if selected:
                self.reason = "Selected suites whose declared paths match the changed files."
                return {"tool_calls": [_tool_call("run_suite", {"suite_name": name}) for name in selected]}
            self.reason = "Only recognized documentation files changed; no test suites are needed."
            return {"content": self.reason}

        run_results = [
            _decode_json(message["content"])
            for message in tool_messages
            if message.get("name") == "run_suite"
        ]
        read_results = {
            _decode_json(message["content"]).get("run_id")
            for message in tool_messages
            if message.get("name") == "read_result"
        }
        unread = [
            result["run_id"]
            for result in run_results
            if result["run_id"] not in read_results
        ]
        if unread:
            return {"tool_calls": [_tool_call("read_result", {"run_id": run_id}) for run_id in unread]}

        if not run_results:
            changed = _tool_value(tool_messages, "changed_files")
            suites = _tool_value(tool_messages, "list_suites")
            selected = _required_suites(changed, suites)
            if selected:
                return {
                    "tool_calls": [
                        _tool_call("run_suite", {"suite_name": name})
                        for name in sorted(selected)
                    ]
                }
            self.reason = "Only recognized documentation files changed; no test suites are needed."
        return {"content": self.reason or "All results were inspected."}


def _tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": f"fake-{next(_FAKE_CALL_IDS)}",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }


def _decode_json(content: str) -> Any:
    return json.loads(content)


def _tool_value(messages: list[dict[str, Any]], name: str) -> Any:
    for message in reversed(messages):
        if message.get("name") == name:
            return _decode_json(message["content"])
    raise ValueError(f"missing result for {name}")


def _llm_safe_tool_content(name: str, content: str) -> str:
    error = _tool_error(content)
    if error:
        return json.dumps({"error": error})
    if name not in {"run_suite", "read_result"}:
        return content
    result = _decode_json(content)
    safe_result = {
        key: result[key]
        for key in ("run_id", "suite", "status", "returncode", "duration_seconds")
        if key in result
    }
    return json.dumps(safe_result)


NON_TEST_PATHS = ("docs/**", "design/**")


def _is_documentation_path(path: str) -> bool:
    if any(path_matches(path, pattern) for pattern in NON_TEST_PATHS):
        return True
    return "/" not in path and path.lower().endswith((".md", ".pdf", ".html"))


def _required_suites(
    changed_files: list[str],
    suites: list[dict[str, Any]],
    branch: str | None = None,
    default_branch: str | None = None,
) -> set[str]:
    suite_names = {suite["name"] for suite in suites}
    if default_branch and branch == default_branch:
        return suite_names
    if not changed_files:
        raise ValueError("changed file list is empty; test scope is unknown")

    required: set[str] = set()
    unknown_paths: list[str] = []
    for path in changed_files:
        matches = {
            suite["name"]
            for suite in suites
            if any(path_matches(path, pattern) for pattern in suite.get("paths", []))
        }
        if matches:
            required.update(matches)
        elif not _is_documentation_path(path):
            unknown_paths.append(path)

    if unknown_paths:
        return suite_names
    return required


@dataclass
class AgentReport:
    changed_files: list[str] = field(default_factory=list)
    reason: str = ""
    results: dict[str, dict[str, Any]] = field(default_factory=dict)
    fallback: bool = False
    no_tests_needed: bool = False
    lessons: list[str] = field(default_factory=list)
    reruns: dict[str, str] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return (
            self.no_tests_needed
            or bool(self.results)
            and all(result.get("status") == "passed" for result in self.results.values())
        )


async def _read_suite_catalog(tools: ToolClient) -> list[dict[str, Any]]:
    return json.loads(await tools.call("list_suites", {}))


async def _fallback_all(
    tools: ToolClient,
    cause: str,
    changed_files: list[str] | None = None,
    completed_runs: dict[str, str] | None = None,
) -> AgentReport:
    report = AgentReport(
        changed_files=changed_files or [],
        reason=f"Safe fallback: {cause}. Ran all registered suites.",
        fallback=True,
    )
    completed_runs = completed_runs or {}
    try:
        suites = await _read_suite_catalog(tools)
        for suite in suites:
            name = suite["name"]
            run_id = completed_runs.get(name)
            if run_id is None:
                run = json.loads(await tools.call("run_suite", {"suite_name": name}))
                run_id = run["run_id"]
            result = json.loads(await tools.call("read_result", {"run_id": run_id}))
            report.results[name] = result
        return report
    except Exception:
        return _fallback_direct(cause, report.changed_files)


async def _fallback_required(
    tools: ToolClient,
    cause: str,
    changed_files: list[str],
    suite_catalog: list[dict[str, Any]],
    branch: str | None,
    default_branch: str | None,
    completed_runs: dict[str, str] | None = None,
    memory_adds: set[str] | None = None,
) -> AgentReport:
    try:
        required = _required_suites(
            changed_files,
            suite_catalog,
            branch=branch,
            default_branch=default_branch,
        )
        required |= _memory_suites(memory_adds, suite_catalog)
    except Exception:
        return await _fallback_all(
            tools,
            cause,
            changed_files,
            completed_runs,
        )

    if not required:
        return AgentReport(
            changed_files=changed_files,
            reason=f"Safe fallback: {cause}. No test suite is required for the changed files.",
            fallback=True,
            no_tests_needed=True,
        )

    report = AgentReport(
        changed_files=changed_files,
        reason=f"Safe fallback: {cause}. Ran suites required by the changed files.",
        fallback=True,
    )
    completed_runs = completed_runs or {}
    try:
        for suite_name in sorted(required):
            run_id = completed_runs.get(suite_name)
            if run_id is None:
                run = json.loads(await tools.call("run_suite", {"suite_name": suite_name}))
                run_id = run["run_id"]
            result = json.loads(await tools.call("read_result", {"run_id": run_id}))
            report.results[suite_name] = result
        return report
    except Exception:
        return await _fallback_all(tools, cause, changed_files, completed_runs)


def _fallback_direct(cause: str, changed_files: list[str] | None = None) -> AgentReport:
    runner = SuiteRunner()
    report = AgentReport(
        changed_files=changed_files or [],
        reason=f"Safe fallback: {cause}. Ran all registered suites directly.",
        fallback=True,
    )
    for suite in SUITES:
        result = runner.run(suite.name)
        report.results[suite.name] = result
    return report


def _memory_suites(memory_adds: set[str] | None, suite_catalog: list[dict[str, Any]]) -> set[str]:
    return set(memory_adds or ()) & {suite["name"] for suite in suite_catalog}


async def _read_lessons(tools: ToolClient) -> list[dict[str, Any]]:
    try:
        content = await tools.call("read_memory", {})
        if _tool_error(content):
            return []
        found = json.loads(content)
    except Exception:
        return []
    if not isinstance(found, list):
        return []
    return [
        lesson
        for lesson in found
        if isinstance(lesson, dict)
        and lesson.get("suite") in {suite.name for suite in SUITES}
        and lesson.get("action") in {"add", "rerun"}
        and isinstance(lesson.get("kind"), str)
        and isinstance(lesson.get("evidence"), str)
    ]


async def _rerun_flaky(tools: ToolClient, report: AgentReport, flaky: set[str]) -> None:
    for suite_name in sorted(flaky):
        result = report.results.get(suite_name)
        if not result or result.get("status") != "failed":
            continue
        try:
            run = json.loads(await tools.call("run_suite", {"suite_name": suite_name}))
            rerun = json.loads(await tools.call("read_result", {"run_id": run["run_id"]}))
        except Exception:
            continue
        if rerun.get("status") not in {"passed", "failed"}:
            continue
        report.reruns[suite_name] = rerun["status"]
        report.results[suite_name] = rerun


async def run_agent(
    tools: ToolClient,
    ask: AskFunction,
    settings: dict[str, Any] | None = None,
    max_steps: int = MAX_STEPS,
    branch: str | None = None,
    default_branch: str | None = None,
) -> AgentReport:
    lessons = await _read_lessons(tools)
    report = await _run_agent_core(
        tools, ask, settings, max_steps, branch, default_branch, lessons
    )
    report.lessons = agent_memory.describe(lessons)
    await _rerun_flaky(tools, report, agent_memory.suites_to_rerun(lessons))
    return report


async def _run_agent_core(
    tools: ToolClient,
    ask: AskFunction,
    settings: dict[str, Any] | None,
    max_steps: int,
    branch: str | None,
    default_branch: str | None,
    lessons: list[dict[str, Any]],
) -> AgentReport:
    settings = settings or {}
    memory_adds = agent_memory.suites_to_add(lessons)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT},
    ]
    if lessons:
        messages.append(
            {
                "role": "user",
                "content": "Lessons from past runs (read_memory): " + json.dumps(lessons),
            }
        )
    changed: list[str] | None = None
    suites_listed = False
    suite_catalog: list[dict[str, Any]] = []
    completed_runs: dict[str, str] = {}
    result_reads: set[str] = set()
    result_data: dict[str, dict[str, Any]] = {}
    steps = 0

    try:
        changed_content = await tools.call("changed_files", {})
        changed_error = _tool_error(changed_content)
        if changed_error:
            messages.append(
                {
                    "role": "user",
                    "content": f"Preflight changed_files tool error: {changed_error}. Retry if possible.",
                }
            )
        else:
            changed = json.loads(changed_content)
            if not isinstance(changed, list) or not all(isinstance(item, str) for item in changed):
                raise ValueError("changed_files returned an invalid result")

        suites_content = await tools.call("list_suites", {})
        suites_error = _tool_error(suites_content)
        if suites_error:
            messages.append(
                {
                    "role": "user",
                    "content": f"Preflight list_suites tool error: {suites_error}. Retry if possible.",
                }
            )
        else:
            suite_catalog = json.loads(suites_content)
            if not isinstance(suite_catalog, list) or not suite_catalog:
                raise ValueError("list_suites returned no suites")
            suites_listed = True

        for _ in range(max_steps + 1):
            message = await asyncio.to_thread(ask, settings, messages, tools.definitions())
            calls = message.get("tool_calls") or []
            if not calls:
                reason = (message.get("content") or "").strip()
                if changed is None or not suites_listed or not reason:
                    raise ValueError("LLM returned an incomplete test plan")
                if set(completed_runs.values()) - result_reads:
                    raise ValueError("LLM finished without reading every test result")

                required = _required_suites(
                    changed,
                    suite_catalog,
                    branch=branch or os.environ.get("CI_COMMIT_BRANCH"),
                    default_branch=default_branch or os.environ.get("CI_DEFAULT_BRANCH"),
                )
                from_memory = _memory_suites(memory_adds, suite_catalog) - required
                required |= from_memory
                missing = required - completed_runs.keys()
                for suite_name in sorted(missing):
                    run = json.loads(await tools.call("run_suite", {"suite_name": suite_name}))
                    run_id = run.get("run_id")
                    if not run_id:
                        raise ValueError(f"run_suite returned no run ID for {suite_name}")
                    completed_runs[suite_name] = run_id
                    result = json.loads(await tools.call("read_result", {"run_id": run_id}))
                    if result.get("status") not in {"passed", "failed"}:
                        raise ValueError("read_result returned an invalid status")
                    result_reads.add(run_id)
                    result_data[run_id] = result
                if missing - from_memory:
                    reason += (
                        " Required suites added by guardrail: "
                        + ", ".join(sorted(missing - from_memory))
                        + "."
                    )
                if missing & from_memory:
                    reason += (
                        " Suites added from memory of past runs: "
                        + ", ".join(sorted(missing & from_memory))
                        + "."
                    )

                results = {
                    suite_name: result_data[run_id]
                    for suite_name, run_id in completed_runs.items()
                }
                return AgentReport(
                    changed_files=changed,
                    reason=reason,
                    results=results,
                    no_tests_needed=not required and not completed_runs,
                )

            if not isinstance(calls, list) or steps + len(calls) > max_steps:
                raise ValueError(f"agent exceeded the {max_steps}-step tool limit")

            messages.append(
                {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "tool_calls": calls,
                }
            )
            for call in calls:
                steps += 1
                function = call.get("function") or {}
                name = function.get("name")
                if name not in ALLOWED_TOOLS:
                    raise ValueError("LLM requested a tool outside the allowlist")
                arguments = function.get("arguments") or "{}"
                if isinstance(arguments, str):
                    arguments = json.loads(arguments)
                if not isinstance(arguments, dict):
                    raise ValueError(f"invalid arguments for {name}")

                content = await tools.call(name, arguments)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", name),
                        "name": name,
                        "content": _llm_safe_tool_content(name, content),
                    }
                )
                if _tool_error(content):
                    continue
                if name == "changed_files":
                    changed = json.loads(content)
                    if not isinstance(changed, list) or not all(isinstance(item, str) for item in changed):
                        raise ValueError("changed_files returned an invalid result")
                elif name == "list_suites":
                    listed = json.loads(content)
                    if not isinstance(listed, list) or not listed:
                        raise ValueError("list_suites returned no suites")
                    suite_catalog = listed
                    suites_listed = True
                elif name == "run_suite":
                    run = json.loads(content)
                    suite_name, run_id = run.get("suite"), run.get("run_id")
                    if suite_name not in {suite.name for suite in SUITES} or not run_id:
                        raise ValueError("run_suite returned an invalid result")
                    completed_runs[suite_name] = run_id
                elif name == "read_result":
                    result = json.loads(content)
                    if result.get("status") not in {"passed", "failed"}:
                        raise ValueError("read_result returned an invalid status")
                    run_id = result.get("run_id")
                    if not run_id:
                        raise ValueError("read_result returned no run ID")
                    result_reads.add(run_id)
                    result_data[run_id] = result

        raise ValueError(f"agent exceeded the {max_steps}-step tool limit")
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}"
        if changed is not None and suite_catalog:
            return await _fallback_required(
                tools,
                detail,
                changed,
                suite_catalog,
                branch=branch or os.environ.get("CI_COMMIT_BRANCH"),
                default_branch=default_branch or os.environ.get("CI_DEFAULT_BRANCH"),
                completed_runs=completed_runs,
                memory_adds=memory_adds,
            )
        return await _fallback_all(tools, detail, changed, completed_runs)


def _settings_from_env() -> dict[str, Any]:
    return {
        "base_url": os.environ.get(
            "LLM_BASE_URL", "https://litellm.kube-ext.isc.heia-fr.ch/v1"
        ),
        "model": os.environ.get("LLM_MODEL", "qwen3.8:27b"),
        "api_key": os.environ.get("LLM_API_KEY", ""),
        "timeout": float(os.environ.get("LLM_TIMEOUT", "60")),
        "branch": os.environ.get("CI_COMMIT_BRANCH"),
        "default_branch": os.environ.get("CI_DEFAULT_BRANCH"),
    }


def render_report(report: AgentReport) -> str:
    suites = ", ".join(sorted(report.results)) or "no suites completed"
    if report.no_tests_needed:
        mode = "safe fallback" if report.fallback else "LLM agent"
        selection = f"{mode} (no suites required)"
    else:
        mode = "safe fallback" if report.fallback else "LLM agent"
        selection = f"{mode} (ran: {suites})"
    lines = [
        "=== Smart CI test-agent report ===",
        f"Changed files: {', '.join(report.changed_files) if report.changed_files else '(none or unavailable)'}",
        f"Selection: {selection}",
        f"Reason: {report.reason}",
    ]
    if report.lessons:
        lines.append("Memory lessons:")
        lines.extend(f"- {lesson}" for lesson in report.lessons)
    else:
        lines.append("Memory lessons: none for these folders")
    for name, status in sorted(report.reruns.items()):
        lines.append(f"Re-run of known flaky suite {name}: {status}")
    lines.append("Suite results:")
    if not report.results:
        lines.append("- No suite results available.")
    for name, result in report.results.items():
        lines.append(
            f"- {name}: {result.get('status', 'unknown')} "
            f"(exit {result.get('returncode', 'n/a')}, {result.get('duration_seconds', 0)}s)"
        )
        log_tail = result.get("log_tail", "").strip()
        if log_tail:
            lines.append("  Log tail:")
            lines.extend(f"    {line}" for line in log_tail.splitlines()[-12:])
    lines.append("=== End report ===")
    return "\n".join(lines)


async def _run_pipeline_agent() -> AgentReport:
    tools = McpTools()
    async with AsyncExitStack() as stack:
        await tools.start(stack)
        ask: AskFunction
        if os.environ.get("FAKE_LLM", "").lower() == "true":
            ask = FakeLLM()
        else:
            ask = ask_llm
        return await run_agent(tools, ask, _settings_from_env())


def _shared_memory() -> tuple[str, str] | None:
    if os.environ.get("CI", "").lower() != "true":
        return None
    url = agent_memory.shared_url(os.environ)
    token = os.environ.get("CI_JOB_TOKEN")
    if not url or not token:
        return None
    return url, token


def _pull_memory() -> None:
    shared = _shared_memory()
    if shared is None:
        return
    memory_file = ARTIFACT_DIR / MEMORY_FILE_NAME
    try:
        remote = agent_memory.download(*shared)
        agent_memory.save(memory_file, agent_memory.merge(agent_memory.load(memory_file), remote))
    except Exception as exc:
        print(f"Shared memory not loaded ({type(exc).__name__})", flush=True)
        return
    print(f"Shared memory loaded: {len(remote)} records", flush=True)


def _push_memory() -> None:
    shared = _shared_memory()
    if shared is None:
        return
    memory_file = ARTIFACT_DIR / MEMORY_FILE_NAME
    try:
        merged = agent_memory.merge(agent_memory.download(*shared), agent_memory.load(memory_file))
        agent_memory.upload(*shared, merged)
        agent_memory.save(memory_file, merged)
    except Exception as exc:
        print(f"Shared memory not saved ({type(exc).__name__})", flush=True)
        return
    print(f"Shared memory saved: {len(merged)} records", flush=True)


def _remember(report: AgentReport) -> None:
    if os.environ.get("CI", "").lower() != "true":
        return
    try:
        agent_memory.record_run(
            ARTIFACT_DIR / MEMORY_FILE_NAME,
            agent_memory.make_record(
                sha=os.environ.get("CI_COMMIT_SHA"),
                branch=os.environ.get("CI_COMMIT_BRANCH"),
                default_branch=os.environ.get("CI_DEFAULT_BRANCH"),
                changed=report.changed_files,
                results=report.results,
                suite_names=[suite.name for suite in SUITES],
                fallback=report.fallback,
                reruns=report.reruns,
            ),
        )
    except Exception as exc:
        print(f"Memory not updated ({type(exc).__name__})", flush=True)
        return
    _push_memory()


def main() -> int:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    junit_report = ARTIFACT_DIR / "web-report.xml"
    if not junit_report.exists():
        junit_report.write_text("<testsuites />\n", encoding="utf-8")
    _pull_memory()
    try:
        report = asyncio.run(_run_pipeline_agent())
    except Exception as exc:
        try:
            changed = get_changed_files() if os.environ.get("CI_COMMIT_SHA") else []
        except Exception:
            changed = []
        report = _fallback_direct(
            f"MCP startup failed ({type(exc).__name__})",
            changed,
        )
    print(render_report(report), flush=True)
    _remember(report)
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
