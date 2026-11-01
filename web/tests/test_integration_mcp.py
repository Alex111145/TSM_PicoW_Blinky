"""Integration test: the real MCP client starts the real MCP server (subprocess, stdio) and calls its tools.
No LLM. The state file has 150 readings: the tools must never see more than the last 100."""
import asyncio
import json
import time
from contextlib import AsyncExitStack

from app.config import Settings
from app.mcp_client import McpTools


def test_mcp_server_tools_list_and_call(tmp_path):
    state = tmp_path / "history.json"
    now = time.time()
    state.write_text(json.dumps({"misure": [{"temperature": 20.0 + i / 100, "humidity": 45.0, "ts": now - (150 - i) * 10}
                                            for i in range(150)]}))

    async def scenario():
        async with AsyncExitStack() as stack:
            tools = McpTools(Settings(state_file=state))
            await tools.start(stack)  # initialize + tools/list
            names = [d["function"]["name"] for d in tools.definitions()]
            schema = tools.definitions()[names.index("get_latest_readings")]["function"]["parameters"]
            latest = json.loads(await tools.call("get_latest_readings", {"n": 3}))
            too_many = await tools.call("get_latest_readings", {"n": 500})
            assessment = json.loads(await tools.call("assess_climate", {}))
            return names, schema, latest, too_many, assessment

    names, schema, latest, too_many, assessment = asyncio.run(scenario())

    assert sorted(names) == ["assess_climate", "get_latest_readings"]
    assert schema["properties"]["n"]["maximum"] == 100  # typed argument, limit visible to the LLM
    assert latest["count"] == 3 and latest["readings"][-1]["temperature"] == 21.49  # newest reading last
    assert too_many.startswith("error")  # n > 100 is refused by the server
    assert assessment["summary"]["readings"] == 100  # only the last 100 of the 150 readings
    assert assessment["summary"]["temperature"]["min"] == 20.5
