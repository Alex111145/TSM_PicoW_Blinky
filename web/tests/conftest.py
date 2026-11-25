import sys
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEB_DIR))  # so that `app` and `mcp_server` can be imported from any working directory

TOOL_CALL = {"id": "1", "type": "function", "function": {"name": "assess_climate", "arguments": "{}"}}


class FakeTools:
    """Stands in for the MCP client: one tool, records the calls."""

    def __init__(self):
        self.calls = []

    def definitions(self):
        return [{"type": "function", "function": {"name": "assess_climate", "description": "", "parameters": {}}}]

    async def call(self, name, arguments):
        self.calls.append((name, arguments))
        return '{"temperature_assessment": "comfortable", "advice": "No action needed."}'


class StubClock:
    """Stub for time.time: returns the time the test sets, so averages and timestamps are exact."""

    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def fake_llm(settings, messages, tools):
    """No real LLM: asks for a tool first, answers once the tool result is back."""
    if messages[-1]["role"] == "tool":
        return {"content": "Fake tip: all good."}
    return {"tool_calls": [TOOL_CALL]}
