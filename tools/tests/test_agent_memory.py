import asyncio
import json
import urllib.error

from pathlib import Path

from tools import agent_memory, agent_memory_sync, test_agent
from tools.test_agent import FakeLLM, render_report, run_agent
from tools.test_agent_tools import SUITES, memory_lessons
from tools.tests.test_test_agent import FakeTools

SUITE_NAMES = [suite.name for suite in SUITES]


def _record(changed, results, branch="feature", main=False, sha="a" * 40, reruns=None):
    return {
        "sha": sha,
        "branch": branch,
        "main": main,
        "time": 0,
        "changed": changed,
        "results": {name: {"status": status} for name, status in results.items()},
        "reruns": reruns or {},
        "skipped": sorted(set(SUITE_NAMES) - results.keys()),
        "fallback": False,
    }


class MemoryTools(FakeTools):
    def __init__(self, changed_files, lessons, failed_suites=(), fail_once=()):
        super().__init__(changed_files, failed_suites)
        self.lessons = lessons
        self.fail_once = set(fail_once)

    def definitions(self):
        return super().definitions() + [
            {"type": "function", "function": {"name": "read_memory", "parameters": {"type": "object"}}}
        ]

    async def call(self, name, arguments):
        if name == "read_memory":
            self.called.append((name, arguments))
            return json.dumps(self.lessons)
        if name == "run_suite" and arguments["suite_name"] in self.fail_once:
            self.failed_suites.add(arguments["suite_name"])
            self.fail_once.discard(arguments["suite_name"])
            result = await super().call(name, arguments)
            self.failed_suites.discard(arguments["suite_name"])
            return result
        return await super().call(name, arguments)


def test_area_groups_paths_by_first_two_folders():
    assert agent_memory.area("web/app/main.py") == "web/app"
    assert agent_memory.area("web/app/static/app.js") == "web/app"
    assert agent_memory.area("tools/test_agent.py") == "tools"
    assert agent_memory.area("README.md") == "."


def test_load_ignores_missing_or_invalid_memory(tmp_path):
    assert agent_memory.load(tmp_path / "missing.json") == []
    broken = tmp_path / "memory.json"
    broken.write_text("{not json", encoding="utf-8")
    assert agent_memory.load(broken) == []
    broken.write_text(json.dumps([{"bad": 1}, _record(["web/app/a.py"], {"web": "passed"})]))
    assert len(agent_memory.load(broken)) == 1


def test_record_run_keeps_only_last_records(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_memory, "MAX_RECORDS", 3)
    memory_file = tmp_path / "memory.json"
    for index in range(5):
        agent_memory.record_run(memory_file, _record([f"web/app/{index}.py"], {"web": "passed"}))
    records = agent_memory.load(memory_file)
    assert [record["changed"] for record in records] == [["web/app/2.py"], ["web/app/3.py"], ["web/app/4.py"]]


def test_make_record_stores_paths_and_status_but_no_logs():
    record = agent_memory.make_record(
        sha="b" * 40,
        branch="main",
        default_branch="main",
        changed=["web/app/main.py"],
        results={"web": {"status": "failed", "duration_seconds": 3, "log_tail": "secret log"}},
        suite_names=SUITE_NAMES,
        fallback=False,
    )
    assert record["main"] is True
    assert record["results"] == {"web": {"status": "failed", "duration_seconds": 3}}
    assert record["skipped"] == ["agent-tests", "firmware-host"]
    assert "secret log" not in json.dumps(record)


def test_suite_that_often_fails_for_the_same_folders_is_added():
    records = [
        _record(["web/app/mcp_server.py"], {"web": "failed", "agent-tests": "failed"}),
        _record(["web/app/mcp_server.py"], {"web": "passed", "agent-tests": "failed"}),
        _record(["web/app/main.py"], {"web": "passed"}),
    ]
    found = agent_memory.lessons(records, ["web/app/recommender.py"], SUITE_NAMES)
    assert agent_memory.suites_to_add(found) == {"agent-tests"}
    assert found[0]["kind"] == "often_fails"


def test_lessons_ignore_unrelated_folders():
    records = [
        _record(["firmware/src/main.c"], {"firmware-host": "failed"}),
        _record(["firmware/src/main.c"], {"firmware-host": "failed"}),
    ]
    assert agent_memory.lessons(records, ["web/app/main.py"], SUITE_NAMES) == []


def test_suite_skipped_on_branch_and_failed_on_main_is_a_missed_failure():
    records = [
        _record(["web/app/main.py"], {"web": "passed"}),
        _record(["web/app/main.py"], {name: "passed" for name in SUITE_NAMES} | {"agent-tests": "failed"}, branch="main", main=True),
    ]
    found = agent_memory.lessons(records, ["web/app/other.py"], SUITE_NAMES)
    assert [(lesson["suite"], lesson["kind"]) for lesson in found] == [("agent-tests", "missed_failure")]


def test_failed_then_passed_on_same_commit_is_flaky():
    records = [
        _record(["web/app/main.py"], {"web": "failed"}, sha="c" * 40),
        _record(["web/app/main.py"], {"web": "passed"}, sha="c" * 40),
    ]
    found = agent_memory.lessons(records, ["web/app/main.py"], SUITE_NAMES)
    assert agent_memory.suites_to_rerun(found) == {"web"}


def test_memory_lessons_reads_memory_file(tmp_path):
    memory_file = tmp_path / "memory.json"
    agent_memory.save(memory_file, [
        _record(["web/app/a.py"], {"web": "passed", "firmware-host": "failed"}),
        _record(["web/app/b.py"], {"web": "passed", "firmware-host": "failed"}),
    ])
    found = memory_lessons(["web/app/c.py"], memory_file)
    assert agent_memory.suites_to_add(found) == {"firmware-host"}


def test_agent_adds_suite_suggested_by_memory_and_reports_it():
    lessons = [{"suite": "agent-tests", "kind": "often_fails", "action": "add", "evidence": "failed in 2 of the last 3 runs"}]
    tools = MemoryTools(["web/app/main.py"], lessons)
    report = asyncio.run(run_agent(tools, FakeLLM()))

    assert report.results.keys() == {"web", "agent-tests"}
    assert "from memory" in report.reason
    assert "agent-tests: often_fails" in render_report(report)


def test_memory_never_removes_required_suites_and_ignores_unknown_suites():
    lessons = [
        {"suite": "rm -rf", "kind": "often_fails", "action": "add", "evidence": "x"},
        {"suite": "web", "kind": "often_fails", "action": "skip", "evidence": "x"},
    ]
    tools = MemoryTools(["web/app/main.py"], lessons)
    report = asyncio.run(run_agent(tools, FakeLLM()))

    assert report.results.keys() == {"web"}
    assert report.lessons == []


def test_agent_reruns_known_flaky_suite_once_after_failure():
    lessons = [{"suite": "web", "kind": "flaky", "action": "rerun", "evidence": "failed and then passed"}]
    tools = MemoryTools(["web/app/main.py"], lessons, fail_once={"web"})
    report = asyncio.run(run_agent(tools, FakeLLM()))

    assert report.reruns == {"web": "passed"}
    assert report.passed is True
    assert "Re-run of known flaky suite web: passed" in render_report(report)


def test_flaky_suite_that_fails_again_still_fails_the_job():
    lessons = [{"suite": "web", "kind": "flaky", "action": "rerun", "evidence": "x"}]
    tools = MemoryTools(["web/app/main.py"], lessons, failed_suites={"web"})
    report = asyncio.run(run_agent(tools, FakeLLM()))

    assert report.reruns == {"web": "failed"}
    assert report.passed is False


def test_agent_without_memory_tool_works_as_before():
    tools = FakeTools(["web/app/main.py"])
    report = asyncio.run(run_agent(tools, FakeLLM()))
    assert report.results.keys() == {"web"}
    assert report.lessons == []


def test_main_records_run_in_memory_only_in_ci(monkeypatch, tmp_path):
    async def fake_agent():
        return test_agent.AgentReport(changed_files=["web/app/main.py"], results={"web": {"status": "passed"}})

    monkeypatch.setattr(test_agent, "ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(test_agent, "_run_pipeline_agent", fake_agent)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("CI_JOB_TOKEN", raising=False)
    test_agent.main()
    assert not (tmp_path / "memory.json").exists()

    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("CI_COMMIT_BRANCH", "feature")
    monkeypatch.setenv("CI_DEFAULT_BRANCH", "main")
    test_agent.main()
    records = agent_memory.load(tmp_path / "memory.json")
    assert len(records) == 1
    assert records[0]["results"] == {"web": {"status": "passed", "duration_seconds": 0}}
    assert records[0]["main"] is False


class FakeResponse:
    def __init__(self, body=b"[]", status=200):
        self.body = body
        self.status = status

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_shared_url_uses_generic_package_registry():
    env = {"CI_API_V4_URL": "https://gitlab.example/api/v4", "CI_PROJECT_ID": "42"}
    assert agent_memory.shared_url(env) == (
        "https://gitlab.example/api/v4/projects/42/packages/generic/ci-agent-memory/1.0.0/memory.json"
    )
    assert agent_memory.shared_url({}) is None
    assert agent_memory.shared_url({"CI_API_V4_URL": "x", "CI_PROJECT_ID": "../1"}) is None


def test_download_sends_job_token_and_treats_404_as_empty():
    seen = []

    def opener(request, timeout):
        seen.append((request.get_method(), request.full_url, request.get_header("Job-token")))
        return FakeResponse(json.dumps([_record(["web/app/a.py"], {"web": "passed"}), {"bad": 1}]).encode())

    records = agent_memory.download("https://gitlab.example/m.json", "tok", opener)
    assert len(records) == 1
    assert seen == [("GET", "https://gitlab.example/m.json", "tok")]

    def missing(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)

    assert agent_memory.download("https://gitlab.example/m.json", "tok", missing) == []


def test_upload_puts_records_with_job_token():
    sent = {}

    def opener(request, timeout):
        sent["method"] = request.get_method()
        sent["token"] = request.get_header("Job-token")
        sent["body"] = json.loads(request.data)
        return FakeResponse(status=201)

    agent_memory.upload("https://gitlab.example/m.json", "tok", [_record(["web/app/a.py"], {"web": "passed"})], opener)
    assert sent["method"] == "PUT"
    assert sent["token"] == "tok"
    assert len(sent["body"]) == 1


def test_merge_removes_duplicates_and_keeps_time_order():
    first = _record(["web/app/a.py"], {"web": "passed"}) | {"id": "1", "time": 2}
    second = _record(["web/app/b.py"], {"web": "failed"}) | {"id": "2", "time": 1}
    merged = agent_memory.merge([first], [second, first])
    assert [record["id"] for record in merged] == ["2", "1"]


def _ci_env(monkeypatch, token="tok"):
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("CI_JOB_TOKEN", token)
    monkeypatch.setenv("CI_API_V4_URL", "https://gitlab.example/api/v4")
    monkeypatch.setenv("CI_PROJECT_ID", "42")


def test_main_pulls_shared_memory_and_writes_record_without_uploading(monkeypatch, tmp_path):
    remote = [_record(["web/app/old.py"], {"web": "failed"}) | {"id": "old", "time": 1}]

    async def fake_agent():
        local = agent_memory.load(tmp_path / "memory.json")
        assert [record["id"] for record in local] == ["old"]
        return test_agent.AgentReport(changed_files=["web/app/main.py"], results={"web": {"status": "passed"}})

    def no_upload(*args):
        raise AssertionError("the agent job must not upload")

    monkeypatch.setattr(test_agent, "ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(test_agent, "_run_pipeline_agent", fake_agent)
    monkeypatch.setattr(agent_memory, "download", lambda url, token: list(remote))
    monkeypatch.setattr(agent_memory, "upload", no_upload)
    _ci_env(monkeypatch)

    assert test_agent.main() == 0
    assert len(agent_memory.load(tmp_path / "memory.json")) == 2
    record = agent_memory.load(tmp_path / "record.json")
    assert len(record) == 1
    assert record[0]["changed"] == ["web/app/main.py"]


def test_shared_memory_errors_never_fail_the_agent_job(monkeypatch, tmp_path, capsys):
    def broken(*args):
        raise urllib.error.URLError("down")

    async def fake_agent():
        return test_agent.AgentReport(changed_files=["web/app/main.py"], results={"web": {"status": "passed"}})

    monkeypatch.setattr(test_agent, "ARTIFACT_DIR", tmp_path)
    monkeypatch.setattr(test_agent, "_run_pipeline_agent", fake_agent)
    monkeypatch.setattr(agent_memory, "download", broken)
    _ci_env(monkeypatch, "secret-token")

    assert test_agent.main() == 0
    out = capsys.readouterr().out
    assert "Shared memory not loaded (URLError)" in out
    assert "secret-token" not in out
    assert len(agent_memory.load(tmp_path / "record.json")) == 1


def test_sync_merges_record_into_shared_memory(tmp_path):
    record_file = tmp_path / "record.json"
    new = _record(["web/app/main.py"], {"web": "passed"}) | {"id": "new", "time": 2}
    agent_memory.save(record_file, [new])
    remote = [_record(["web/app/old.py"], {"web": "failed"}) | {"id": "old", "time": 1}]
    uploaded = []
    env = {"CI_JOB_TOKEN": "tok", "CI_API_V4_URL": "https://gitlab.example/api/v4", "CI_PROJECT_ID": "42"}

    original = (agent_memory.download, agent_memory.upload)
    agent_memory.download = lambda url, token: list(remote)
    agent_memory.upload = lambda url, token, records: uploaded.append((url, records))
    try:
        assert agent_memory_sync.sync(record_file, env) == 0
        assert agent_memory_sync.sync(record_file, env | {"CI_JOB_TOKEN": ""}) == 0
    finally:
        agent_memory.download, agent_memory.upload = original

    assert len(uploaded) == 1
    url, records = uploaded[0]
    assert url.endswith("/projects/42/packages/generic/ci-agent-memory/1.0.0/memory.json")
    assert [record["id"] for record in records] == ["old", "new"]


def test_sync_without_record_does_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_memory, "download", lambda *args: (_ for _ in ()).throw(AssertionError("no download")))
    env = {"CI_JOB_TOKEN": "tok", "CI_API_V4_URL": "https://gitlab.example/api/v4", "CI_PROJECT_ID": "42"}
    assert agent_memory_sync.sync(tmp_path / "record.json", env) == 0


def test_sync_reports_registry_error_without_token(tmp_path, monkeypatch, capsys):
    record_file = tmp_path / "record.json"
    agent_memory.save(record_file, [_record(["web/app/main.py"], {"web": "passed"})])

    def broken(*args):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(agent_memory, "download", broken)
    env = {"CI_JOB_TOKEN": "secret-token", "CI_API_V4_URL": "https://gitlab.example/api/v4", "CI_PROJECT_ID": "42"}
    assert agent_memory_sync.sync(record_file, env) == 1
    out = capsys.readouterr().out
    assert "Shared memory not saved (URLError)" in out
    assert "secret-token" not in out


def test_sync_module_does_not_need_mcp():
    import subprocess
    import sys

    code = "import sys; sys.modules['mcp'] = None; import tools.agent_memory_sync"
    result = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[2], capture_output=True)
    assert result.returncode == 0, result.stderr.decode()
