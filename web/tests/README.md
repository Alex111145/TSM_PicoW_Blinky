# tests

pytest tests for the web app, MCP part (ticket T26). No real LLM, no broker, no network: the LLM and, where needed, the MCP tools are fakes (`conftest.py`).

| Type | File | What is real | What is fake |
|---|---|---|---|
| **Unit** | `test_unit_tool_loop.py` | the orchestrator (tool loop in `app/llm.py`) | LLM, MCP tools |
| **Integration** | `test_integration_mcp.py` | MCP client + MCP server (subprocess, stdio): `tools/list`, `tools/call`, limit of 100 readings | — (no LLM involved) |
| **End-to-end** | `test_e2e_recommendation.py` | server, page, browser (Playwright, headless Chromium): click «Get recommendation» → text appears; click «Get temperature» → reading appears | LLM, MCP tools |

Unit tests:

- tool call, then final answer; the first prompt contains no readings; the tool result goes back to the LLM
- the LLM never gives a final answer → stops after 5 calls, rule-based text
- the LLM is down (e.g. 503) → rule-based text

## Run

```
pip install -r web/requirements-test.txt
python -m playwright install chromium     # once, for the end-to-end test
python -m pytest web/tests -v
```

Takes ≈10 s. Without Playwright the end-to-end test is skipped, the others still run.

## In CI

Same commands. On Linux runners use `python -m playwright install --with-deps chromium` (installs the system libraries too), or an image that has them, e.g. `mcr.microsoft.com/playwright/python`. No secrets needed: there is no LLM key in the tests.
