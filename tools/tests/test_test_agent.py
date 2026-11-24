import asyncio
import json

import pytest

from tools.test_agent import FakeLLM, McpTools, run_agent
from tools import test_agent_tools
from tools.test_agent_tools import SUITES, SuiteRunner


class FakeTools:
    def __init__(self, changed_files, failed_suites=()):
        self.changed = changed_files
        self.failed_suites = set(failed_suites)
        self.runs = {}
        self.called = []

    def definitions(self):
        return [
            {"type": "function", "function": {"name": name, "parameters": {"type": "object"}}}
            for name in ("changed_files", "list_suites", "run_suite", "read_result")
        ]

    async def call(self, name, arguments):
        self.called.append((name, arguments))
        if name == "changed_files":
            return json.dumps(self.changed)
        if name == "list_suites":
            return json.dumps(
                [
                    {"name": suite.name, "description": suite.description, "paths": list(suite.paths)}
                    for suite in SUITES
                ]
            )
        if name == "run_suite":
            suite_name = arguments["suite_name"]
            if suite_name not in {suite.name for suite in SUITES}:
                raise ValueError("unknown suite")
            run_id = f"run-{suite_name}"
            result = {
                "run_id": run_id,
                "suite": suite_name,
                "status": "failed" if suite_name in self.failed_suites else "passed",
                "returncode": 1 if suite_name in self.failed_suites else 0,
                "duration_seconds": 0.01,
                "log_tail": "ok",
            }
            self.runs[run_id] = result
            return json.dumps(result)
        if name == "read_result":
            return json.dumps(self.runs[arguments["run_id"]])
        raise ValueError(f"unknown MCP tool {name}")


def test_fake_llm_runs_only_web_suite_for_web_changes_and_reads_result():
    tools = FakeTools(["web/app/main.py"])
    fake_llm = FakeLLM()

    def inspect_results(settings, messages, definitions):
        for message in messages:
            if message.get("name") in {"run_suite", "read_result"}:
                assert "log_tail" not in message["content"]
                assert "ok" not in message["content"]
        return fake_llm(settings, messages, definitions)

    report = asyncio.run(run_agent(tools, inspect_results))

    assert report.fallback is False
    assert report.results.keys() == {"web"}
    assert report.results["web"]["status"] == "passed"
    assert "match" in report.reason
    assert [name for name, _ in tools.called if name == "run_suite"] == ["run_suite"]
    assert [name for name, _ in tools.called if name == "read_result"] == ["read_result"]


def test_failed_suite_result_fails_the_agent_report():
    tools = FakeTools(["web/app/main.py"], failed_suites={"web"})
    report = asyncio.run(run_agent(tools, FakeLLM()))

    assert report.results["web"]["status"] == "failed"
    assert report.passed is False


def test_llm_failure_falls_back_to_every_registered_suite():
    tools = FakeTools(["web/app/main.py"])

    def unavailable_llm(_settings, _messages, _tools):
        _ = (_settings, _messages, _tools)
        raise TimeoutError("school LLM unavailable")

    report = asyncio.run(run_agent(tools, unavailable_llm))

    assert report.fallback is True
    assert set(report.results) == {suite.name for suite in SUITES}
    assert all(result["status"] == "passed" for result in report.results.values())
    assert "Safe fallback" in report.reason


def test_invalid_tool_call_falls_back_instead_of_running_arbitrary_command():
    tools = FakeTools(["web/app/main.py"])

    def invalid_llm(_settings, _messages, _tools):
        _ = (_settings, _messages, _tools)
        return {
            "tool_calls": [
                {
                    "id": "bad",
                    "type": "function",
                    "function": {"name": "run_shell", "arguments": '{"command":"rm -rf /"}'},
                }
            ]
        }

    report = asyncio.run(run_agent(tools, invalid_llm))

    assert report.fallback is True
    assert set(report.results) == {suite.name for suite in SUITES}
    assert not any(name == "run_shell" for name, _ in tools.called)


def test_tool_step_limit_triggers_all_suite_fallback():
    tools = FakeTools(["web/app/main.py"])
    report = asyncio.run(run_agent(tools, FakeLLM(), max_steps=1))

    assert report.fallback is True
    assert set(report.results) == {suite.name for suite in SUITES}


def test_unknown_suite_is_rejected_by_runner():
    with pytest.raises(ValueError, match="unknown test suite"):
        SuiteRunner().run("arbitrary-command")


def test_changed_files_uses_gitlab_before_and_current_commit(monkeypatch):
    before = "a" * 40
    after = "b" * 40
    monkeypatch.setenv("CI_COMMIT_BEFORE_SHA", before)
    monkeypatch.setenv("CI_COMMIT_SHA", after)
    commands = []

    def fake_git(args):
        commands.append(args)
        return b"web/index.html\0firmware/src/main.c\0"

    monkeypatch.setattr(test_agent_tools, "_run_git", fake_git)

    assert test_agent_tools.get_changed_files() == ["web/index.html", "firmware/src/main.c"]
    assert commands == [["diff", "--name-only", "-z", before, after]]


def test_first_push_compares_to_default_branch(monkeypatch):
    monkeypatch.setenv("CI_PIPELINE_SOURCE", "push")
    monkeypatch.setenv("CI_DEFAULT_BRANCH", "main")
    monkeypatch.setenv("CI_COMMIT_BEFORE_SHA", "0" * 40)
    monkeypatch.setenv("CI_COMMIT_SHA", "b" * 40)
    commands = []

    def fake_git(args):
        commands.append(args)
        return b"web/app/main.py\0"

    monkeypatch.setattr(test_agent_tools, "_run_git", fake_git)

    assert test_agent_tools.get_changed_files() == ["web/app/main.py"]
    assert commands == [
        ["rev-parse", "--verify", "refs/remotes/origin/main"],
        ["diff", "--name-only", "-z", "refs/remotes/origin/main...b" + "b" * 39],
    ]


def test_mcp_server_exposes_only_four_read_and_test_tools():
    async def get_names():
        client = McpTools()
        from contextlib import AsyncExitStack

        async with AsyncExitStack() as stack:
            await client.start(stack)
            return {tool["function"]["name"] for tool in client.definitions()}

    assert asyncio.run(get_names()) == {
        "changed_files",
        "list_suites",
        "run_suite",
        "read_result",
    }
