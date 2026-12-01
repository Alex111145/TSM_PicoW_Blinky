import sys
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEB_DIR))  # so that `app` and `mcp_server` can be imported from any working directory

TOOL_CALL = {"id": "1", "type": "function", "function": {"name": "assess_climate", "arguments": "{}"}}


class SpyTools:
    """Spy (with a canned answer) for the MCP client: one tool that always returns the same JSON and records the calls in `calls`,
    which the unit test asserts. In the integration test the recording is not used, it only answers like a stub."""

    def __init__(self):
        self.calls = []

    def definitions(self):
        return [{"type": "function", "function": {"name": "assess_climate", "description": "", "parameters": {}}}]

    async def call(self, name, arguments):
        self.calls.append((name, arguments))
        return '{"temperature_assessment": "comfortable", "advice": "No action needed."}'


class StubClock:
    """Stub for time.time: returns the time the test sets (canned answer, never asserted), so averages and timestamps are exact."""

    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def stub_llm(settings, messages, tools):
    """Stub for the LLM: canned replies (a tool call first, a fixed text once the tool result is back); the test never asserts on it."""
    if messages[-1]["role"] == "tool":
        return {"content": "Fake tip: all good."}
    return {"tool_calls": [TOOL_CALL]}
