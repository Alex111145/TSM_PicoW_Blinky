import asyncio
import json
import sys
import subprocess
import tempfile
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import test_agent, test_agent_tools
from tools.test_agent import AgentReport, FakeLLM, McpTools, ask_llm, render_report, run_agent
from tools.test_agent_tools import SUITES, SuiteRunner, path_matches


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


def test_docs_only_change_does_not_run_test_suites():
    tools = FakeTools(["docs/master_plan.md", "design/design_specification.pdf"])
    report = asyncio.run(run_agent(tools, FakeLLM()))

    assert report.no_tests_needed is True
    assert report.passed is True
    assert report.results == {}
    assert not any(name == "run_suite" for name, _ in tools.called)


def test_guardrail_runs_suite_matching_changed_path_if_llm_omits_it():
    tools = FakeTools(["web/app/llm.py"])

    def select_agent_tests_only(_settings, messages, _definitions):
        _ = (_settings, _definitions)
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        names = {message.get("name") for message in tool_messages}
        if not names:
            return {
                "tool_calls": [
                    {
                        "id": "changed",
                        "type": "function",
                        "function": {"name": "changed_files", "arguments": "{}"},
                    },
                    {
                        "id": "suites",
                        "type": "function",
                        "function": {"name": "list_suites", "arguments": "{}"},
                    },
                ]
            }
        if "run_suite" not in names:
            return {
                "tool_calls": [
                    {
                        "id": "run",
                        "type": "function",
                        "function": {
                            "name": "run_suite",
                            "arguments": '{"suite_name":"agent-tests"}',
                        },
                    }
                ]
            }
        if "read_result" not in names:
            return {
                "tool_calls": [
                    {
                        "id": "read",
                        "type": "function",
                        "function": {
                            "name": "read_result",
                            "arguments": '{"run_id":"run-agent-tests"}',
                        },
                    }
                ]
            }
        return {"content": "Only agent-tests are needed."}

    report = asyncio.run(run_agent(tools, select_agent_tests_only))

    assert set(report.results) == {"agent-tests", "web"}
    assert "Required suites added by guardrail: web" in report.reason


def test_main_branch_runs_all_suites_even_for_web_change():
    tools = FakeTools(["web/app/main.py"])
    report = asyncio.run(
        run_agent(
            tools,
            FakeLLM(),
            settings={"branch": "main", "default_branch": "main"},
        )
    )

    assert set(report.results) == {suite.name for suite in SUITES}


def test_unmapped_non_documentation_path_runs_all_suites():
    tools = FakeTools(["cicd/Dockerfile"])
    report = asyncio.run(run_agent(tools, FakeLLM()))

    assert set(report.results) == {suite.name for suite in SUITES}


def test_llm_failure_falls_back_to_required_web_suite():
    tools = FakeTools(["web/app/main.py"])

    def unavailable_llm(_settings, _messages, _tools):
        _ = (_settings, _messages, _tools)
        raise TimeoutError("school LLM unavailable")

    report = asyncio.run(run_agent(tools, unavailable_llm))

    assert report.fallback is True
    assert set(report.results) == {"web"}
    assert all(result["status"] == "passed" for result in report.results.values())
    assert "Safe fallback" in report.reason


def test_llm_failure_skips_suites_for_docs_only_change():
    tools = FakeTools(["docs/master_plan.md"])

    def unavailable_llm(_settings, _messages, _tools):
        _ = (_settings, _messages, _tools)
        raise TimeoutError("school LLM unavailable")

    report = asyncio.run(run_agent(tools, unavailable_llm))

    assert report.fallback is True
    assert report.no_tests_needed is True
    assert report.results == {}
    assert not any(name == "run_suite" for name, _ in tools.called)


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
    assert set(report.results) == {"web"}
    assert not any(name == "run_shell" for name, _ in tools.called)


def test_tool_step_limit_runs_only_suites_required_by_changed_paths():
    tools = FakeTools(["web/app/main.py"])
    report = asyncio.run(run_agent(tools, FakeLLM(), max_steps=1))

    assert report.fallback is True
    assert set(report.results) == {"web"}


def test_render_report_identifies_path_fallback_and_docs_only_skip():
    path_fallback = render_report(
        AgentReport(fallback=True, results={"web": {"status": "passed"}})
    )
    docs_skip = render_report(
        AgentReport(fallback=True, no_tests_needed=True)
    )
    llm_docs_skip = render_report(AgentReport(no_tests_needed=True))

    assert "Selection: safe fallback (ran: web)" in path_fallback
    assert "Selection: safe fallback (no suites required)" in docs_skip
    assert "Selection: LLM agent (no suites required)" in llm_docs_skip


def test_ask_llm_reports_missing_api_key():
    with pytest.raises(RuntimeError, match="LLM_API_KEY is not configured"):
        ask_llm({"api_key": ""}, [], [])


def test_ask_llm_reports_http_errors_without_exposing_request_details(monkeypatch):
    def fail_request(_request, timeout):
        _ = (_request, timeout)
        raise urllib.error.HTTPError(
            "https://llm.invalid/chat/completions",
            503,
            "unavailable",
            hdrs=None,
            fp=None,
        )

    monkeypatch.setattr(test_agent.urllib.request, "urlopen", fail_request)

    with pytest.raises(RuntimeError, match="LLM request failed \\(HTTPError\\)") as error:
        ask_llm(
            {"api_key": "test-key", "base_url": "https://llm.invalid", "timeout": 1, "model": "test"},
            [],
            [],
        )
    assert "test-key" not in str(error.value)


@pytest.mark.parametrize(
    ("passed", "expected_code"),
    [(True, 0), (False, 1)],
)
def test_main_returns_exit_code_from_agent_report(monkeypatch, tmp_path, passed, expected_code):
    async def fake_agent():
        return AgentReport(no_tests_needed=passed, results={} if passed else {"web": {"status": "failed"}})

    monkeypatch.setattr(test_agent, "ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(test_agent, "_run_pipeline_agent", fake_agent)

    assert test_agent.main() == expected_code


def test_mcp_tool_error_is_returned_as_string_for_llm():
    client = McpTools()

    class FailedSession:
        async def call_tool(self, name, arguments):
            _ = (name, arguments)
            return SimpleNamespace(
                isError=True,
                content=[SimpleNamespace(text="unknown suite")],
            )

    client.session = FailedSession()

    response = asyncio.run(client.call("run_suite", {"suite_name": "unknown"}))

    assert json.loads(response) == {"error": "unknown suite"}


def test_agent_can_correct_tool_call_after_tool_error():
    class RecoverableTools(FakeTools):
        async def call(self, name, arguments):
            if name == "run_suite" and arguments.get("suite_name") == "not-a-suite":
                self.called.append((name, arguments))
                return json.dumps({"error": "unknown suite"})
            return await super().call(name, arguments)

    tools = RecoverableTools(["web/index.html"])

    def correct_after_error(_settings, messages, _definitions):
        _ = (_settings, _definitions)
        tool_messages = [message for message in messages if message.get("role") == "tool"]
        suite_results = [
            message for message in tool_messages if message.get("name") == "run_suite"
        ]
        suite_result = suite_results[-1] if suite_results else None
        if suite_result is None:
            return {
                "tool_calls": [
                    {
                        "id": "bad-suite",
                        "type": "function",
                        "function": {
                            "name": "run_suite",
                            "arguments": '{"suite_name":"not-a-suite"}',
                        },
                    }
                ]
            }
        if json.loads(suite_result["content"]).get("error"):
            return {
                "tool_calls": [
                    {
                        "id": "web-suite",
                        "type": "function",
                        "function": {
                            "name": "run_suite",
                            "arguments": '{"suite_name":"web"}',
                        },
                    }
                ]
            }
        if not any(message.get("name") == "read_result" for message in tool_messages):
            return {
                "tool_calls": [
                    {
                        "id": "read-web",
                        "type": "function",
                        "function": {
                            "name": "read_result",
                            "arguments": '{"run_id":"run-web"}',
                        },
                    }
                ]
            }
        return {"content": "The web suite passed."}

    report = asyncio.run(run_agent(tools, correct_after_error))

    assert report.fallback is False
    assert report.results["web"]["status"] == "passed"
    assert [arguments.get("suite_name") for name, arguments in tools.called if name == "run_suite"] == [
        "not-a-suite",
        "web",
    ]


def test_suite_runner_marks_command_timeout(monkeypatch, tmp_path):
    suite = test_agent_tools.Suite(
        name="slow-test",
        description="A test suite that times out.",
        paths=("tools/**",),
        cwd=".",
        commands=((sys.executable, "-c", "import time; time.sleep(2)"),),
        timeout_seconds=1,
    )
    monkeypatch.setattr(test_agent_tools, "SUITES_BY_NAME", {suite.name: suite})
    monkeypatch.setattr(test_agent_tools, "ARTIFACT_DIR", tmp_path)

    result = SuiteRunner().run("slow-test")

    assert result["status"] == "failed"
    assert result["returncode"] == 124
    assert "Suite timed out after 1 seconds" in result["log_tail"]


def test_unknown_suite_is_rejected_by_runner():
    with pytest.raises(ValueError, match="unknown test suite"):
        SuiteRunner().run("arbitrary-command")


def test_changed_files_uses_gitlab_before_and_current_commit(monkeypatch):
    before = "a" * 40
    after = "b" * 40
    monkeypatch.setenv("CI_COMMIT_BEFORE_SHA", before)
    monkeypatch.setenv("CI_COMMIT_SHA", after)
    commands = []

    def fake_git(args, *_):
        commands.append(args)
        return b"web/index.html\0firmware/src/main.c\0"

    monkeypatch.setattr(test_agent_tools, "_run_git", fake_git)

    assert test_agent_tools.get_changed_files() == ["web/index.html", "firmware/src/main.c"]
    assert commands == [["diff", "--name-only", "-z", before, after]]


def test_changed_files_retries_default_branch_when_before_sha_is_missing(monkeypatch):
    before = "a" * 40
    after = "b" * 40
    monkeypatch.setenv("CI_COMMIT_BEFORE_SHA", before)
    monkeypatch.setenv("CI_COMMIT_SHA", after)
    monkeypatch.setenv("CI_DEFAULT_BRANCH", "main")
    commands = []

    def fake_git(args, *_):
        commands.append(args)
        if args[:2] == ["diff", "--name-only"] and args[-2] == before:
            raise subprocess.CalledProcessError(128, ["git", *args])
        if args[:2] == ["rev-parse", "--verify"]:
            return b"origin/main"
        return b"docs/README.md\0"

    monkeypatch.setattr(test_agent_tools, "_run_git", fake_git)

    assert test_agent_tools.get_changed_files() == ["docs/README.md"]
    assert commands == [
        ["diff", "--name-only", "-z", before, after],
        ["rev-parse", "--verify", "refs/remotes/origin/main"],
        ["diff", "--name-only", "-z", "refs/remotes/origin/main...b" + "b" * 39],
    ]


def test_changed_files_propagates_error_when_default_branch_retry_fails(monkeypatch):
    before = "a" * 40
    after = "b" * 40
    monkeypatch.setenv("CI_COMMIT_BEFORE_SHA", before)
    monkeypatch.setenv("CI_COMMIT_SHA", after)
    monkeypatch.setenv("CI_DEFAULT_BRANCH", "main")
    commands = []

    def fake_git(args, *_):
        commands.append(args)
        if args[:2] == ["rev-parse", "--verify"]:
            return b"origin/main"
        if args[0] == "diff":
            raise subprocess.CalledProcessError(128, ["git", *args])
        raise AssertionError(f"Unexpected git command: {args}")

    monkeypatch.setattr(test_agent_tools, "_run_git", fake_git)

    with pytest.raises(subprocess.CalledProcessError):
        test_agent_tools.get_changed_files()

    assert all(args[0] != "show" for args in commands)


def test_first_push_compares_to_default_branch(monkeypatch):
    monkeypatch.setenv("CI_PIPELINE_SOURCE", "push")
    monkeypatch.setenv("CI_DEFAULT_BRANCH", "main")
    monkeypatch.setenv("CI_COMMIT_BEFORE_SHA", "0" * 40)
    monkeypatch.setenv("CI_COMMIT_SHA", "b" * 40)
    commands = []

    def fake_git(args, *_):
        commands.append(args)
        return b"web/app/main.py\0"

    monkeypatch.setattr(test_agent_tools, "_run_git", fake_git)

    assert test_agent_tools.get_changed_files() == ["web/app/main.py"]
    assert commands == [
        ["rev-parse", "--verify", "refs/remotes/origin/main"],
        ["diff", "--name-only", "-z", "refs/remotes/origin/main...b" + "b" * 39],
    ]


def test_changed_files_uses_real_temporary_git_repository(monkeypatch):
    with tempfile.TemporaryDirectory() as temporary_directory:
        repo = Path(temporary_directory)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "CI Agent Test"], cwd=repo, check=True)
        subprocess.run(
            ["git", "config", "user.email", "ci-agent-test@example.invalid"],
            cwd=repo,
            check=True,
        )
        changed_file = repo / "web" / "app.py"
        changed_file.parent.mkdir()
        changed_file.write_text("first\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=repo, check=True)
        before = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()
        changed_file.write_text("second\n", encoding="utf-8")
        subprocess.run(["git", "commit", "-q", "-am", "change web"], cwd=repo, check=True)
        after = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()

        monkeypatch.setenv("CI_COMMIT_BEFORE_SHA", before)
        monkeypatch.setenv("CI_COMMIT_SHA", after)

        assert test_agent_tools.get_changed_files(repo) == ["web/app.py"]


@pytest.mark.parametrize(
    ("path", "pattern", "expected"),
    [
        ("web/app/main.py", "web/**", True),
        ("web/index.html", "web/**", True),
        ("firmware/src/main.c", "web/**", False),
        ("tools/tests/test_agent.py", "tools/tests/**", True),
        ("tools/test_agent.py", "tools/tests/**", False),
    ],
)
def test_path_matches(path, pattern, expected):
    assert path_matches(path, pattern) is expected


def test_mcp_server_exposes_only_read_and_test_tools():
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
        "read_memory",
    }
