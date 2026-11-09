"""Unit tests: the orchestrator (tool loop) alone, with a fake LLM and fake MCP tools. No network, no LLM."""
import asyncio

from conftest import TOOL_CALL, FakeTools, fake_llm

from app.config import Settings
from app.llm import MAX_STEPS, Recommender, run_tool_loop

READINGS = [{"temperature": 22.0, "humidity": 45.0, "ts": 0.0}]


def test_tool_call_then_final_answer():
    tools, seen = FakeTools(), []

    def llm(settings, messages, tool_defs):
        seen.append(list(messages))
        return fake_llm(settings, messages, tool_defs)

    text, used = asyncio.run(run_tool_loop(Settings(), tools, llm))

    assert text == "Fake tip: all good."
    assert used == ["assess_climate"]
    assert tools.calls == [("assess_climate", {})]  # JSON string arguments are parsed
    assert "22" not in seen[0][1]["content"]  # the first prompt contains no readings
    assert seen[1][-1]["role"] == "tool" and "comfortable" in seen[1][-1]["content"]  # tool result sent back


def test_iteration_limit_falls_back_to_rules():
    calls = []

    def llm_never_done(settings, messages, tool_defs):
        calls.append(1)
        return {"tool_calls": [TOOL_CALL]}

    r = asyncio.run(Recommender(Settings(), tools=FakeTools(), ask=llm_never_done).get(READINGS, refresh=True))

    assert len(calls) == MAX_STEPS
    assert r["source"] == "rules" and "22.0 °C" in r["text"]


def test_llm_down_falls_back_to_rules():
    def llm_down(settings, messages, tool_defs):
        raise OSError("503 Service Unavailable")

    r = asyncio.run(Recommender(Settings(), tools=FakeTools(), ask=llm_down).get(READINGS, refresh=True))

    assert r["source"] == "rules" and r["tools_used"] == []
