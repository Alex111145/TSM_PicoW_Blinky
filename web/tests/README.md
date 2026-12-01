# tests

All web test cases (also the Cypress frontend tests in `../frontend-tests/`) with purpose, type and test double: [`../web-tests.md`](../web-tests.md).

pytest tests for the web app, MCP part (ticket T26); more backend tests for #18: `test_unit_payload.py`, `test_unit_store.py`, `test_unit_settings.py`, `test_integration_data_path.py`. No real LLM, no broker, no network: the LLM is a stub and, where needed, the MCP tools are a spy with canned answers (`conftest.py`); terms and the list of all doubles: [`../web-tests.md`](../web-tests.md#test-doubles-used).

| Type | File | What is real | What is replaced (test double) |
|---|---|---|---|
| **Unit** | `test_unit_tool_loop.py` | the orchestrator (tool loop in `app/llm.py`) | LLM (stub `stub_llm`), MCP tools (spy `SpyTools`) |
| **Integration** | `test_integration_mcp.py` | MCP client + MCP server (subprocess, stdio): `tools/list`, `tools/call`, limit of 100 readings | — (no LLM involved) |
| **Integration (frontend ↔ backend)** | `test_integration_frontend_backend.py` | server, page, browser (Playwright, headless Chromium): click «Get recommendation» → text appears; click «Get temperature» → reading appears | LLM (stub `stub_llm`), MCP tools (spy `SpyTools`); no broker |

Unit tests:

- tool call, then final answer; the first prompt contains no readings; the tool result goes back to the LLM
- the LLM never gives a final answer → stops after 5 calls, rule-based text
- the LLM is down (e.g. 503) → rule-based text

## Run

```
pip install -r web/requirements-test.txt
python -m playwright install chromium     # once, for the browser test (test_integration_frontend_backend.py)
python -m pytest web/tests -v
```

Takes ≈10 s. Without Playwright the browser test is skipped, the others still run.

## In CI

GitLab runs these tests in the `web-test` job on every commit (every branch and tag, also on a manual start). The job installs `libatomic1` (required by Playwright's Node driver in the slim Python image) and the test requirements, then runs `python -m playwright install --with-deps chromium` to install Chromium and its Linux dependencies before running pytest. No secrets are needed: there is no LLM key in the tests.
