# Web tests

Test cases of the web app (dashboard page + FastAPI backend), ticket #18. For each test: purpose, type, test double and why, link.

The course asks for 2 frontend unit tests with Cypress and test doubles, and 1 integration or end-to-end test of a key feature. They are tests 1 to 3. The backend tests (4 to 9) were written before and cover the parts the page depends on.

All tests run in GitLab CI on every commit, on every branch, also when `web/` did not change (jobs `web-frontend-test` and `web-test`, JUnit report in the merge request). The two jobs need no Docker-in-Docker and take about a minute each, in parallel to the other jobs. The web image and compose jobs still run only when `web/` changes. None of them needs a broker, the school LLM or a key.

## Test doubles used

Terms as in xUnit Test Patterns (Meszaros): a **dummy** is passed but never really used; a **stub** returns canned answers and the test does not assert on it; a **spy** records the calls and the test asserts on them afterwards; a **fake** is a working but lightweight implementation; a **mock** has pre-programmed expectations and fails by itself when they are not met. Each double appears once:

| Double | Kind | What it does | Where used | Why |
|---|---|---|---|---|
| `stub_llm` (conftest.py) | stub | canned LLM replies: a tool call first, then a fixed text; never asserted | tests 3, 4 | the school LLM is slow, needs a key and answers differently each time |
| `llm_down` (local function) | stub | always raises `OSError` (503) | test 4 | check the fallback to the rule-based text |
| `SpyTools` (conftest.py) | spy with canned answer | MCP client with one tool: returns a fixed JSON and records the calls in `calls`; test 4 asserts on them | test 4 (spy); test 3 (only answers, like a stub) | no MCP subprocess needed; the test checks that the tool was called with the parsed arguments |
| wrapper `llm` with the `seen` list (local function) | spy | wraps `stub_llm` and records the messages it receives; asserted | test 4 | check that the first prompt has no readings and that the tool result goes back to the LLM |
| `llm_never_done` (local function) | spy | always asks for a tool and counts its calls; the test asserts the count | test 4 | check that the loop stops after `MAX_STEPS` LLM calls |
| `StubClock` (conftest.py) | stub | time source that returns the time the test sets | tests 7, 9 | timestamps and 10-minute periods are exact without waiting |
| `SpyMqttClient` (test_integration_data_path.py) | spy | replaces paho: opens no connection, records credentials, address and subscriptions; asserted | test 9 | no broker needed |
| `cy.stub(win, 'fetch')` (Sinon) | stub (its calls are also asserted with `calledWith`) | answers per URL with fixed JSON or a network error | test 1 | cut the page off from the backend |
| `cy.spy(win, 'fetch')` (Sinon) | spy | records the calls, the real `fetch` still runs | test 2 | check how many requests and which URL |
| `cy.intercept(..., { body })` | stub | fixed (and delayed) HTTP answer for `/raccomandazione` | test 2 | predictable text, visible «waiting» state |
| `DUMMY_CHART` (Cypress) | dummy | `window.Chart` whose `update()` does nothing; replaces the Chart.js file from the CDN via `cy.intercept`; no test looks at the chart | tests 1, 2 | no internet, no canvas drawing |

No fake is used: the real `Store`, `Settings` and MCP server run in the tests, or the component is replaced by a stub or a spy.

We use no mock objects with pre-programmed expectations: state verification (check the result) plus spies (check the recorded calls afterwards) is enough for these tests, and it is easier to read than a double that fails inside the code under test.

## Required tests

### 1. «Get temperature» shows the last reading

- **Purpose:** after a click on «Get temperature» the page calls `GET /misure` once and shows the last reading rounded (`22.5 °C · 45 %`); nothing is fetched before the click; the button is disabled while the request runs. A second test checks the error case: if `/misure` fails, the page shows «not available» and the button works again.
- **Type:** unit test of the frontend (Cypress). The page runs in a real browser, but without the backend.
- **Test double:** **Sinon stub** on `window.fetch` that answers per URL with fixed JSON (`/misure` after 300 ms, or a network error in the second test); **dummy** Chart.js (`cy.intercept` on the CDN).
  - Why a stub: the unit under test is the page's code (button handler, rounding, text). A stub cuts it off from the backend, so the test is fast, does not depend on readings and fails only if the page is wrong. Sinon stubs also record the calls, so the test can check with `calledWith` that `/misure` is called only after the click.
  - Why a dummy chart: the real Chart.js would be loaded from the internet and draw on a canvas, which this test does not check.
- **Link:** [`frontend-tests/cypress/e2e/dashboard_unit.cy.js`](frontend-tests/cypress/e2e/dashboard_unit.cy.js), `describe('«Get temperature» button')`, tests «shows the last reading from GET /misure» and «shows "not available" when GET /misure fails».

### 2. «Get recommendation» calls the backend once and shows the answer

- **Purpose:** a click sends exactly one request `GET /raccomandazione?refresh=true`; while it runs the button is disabled and «Thinking…» is shown (so a user cannot flood the shared school LLM); then the text and the source line (`generated by qwen3.8:27b · tools: assess_climate`) appear and the button is enabled again.
- **Type:** unit test of the frontend (Cypress).
- **Test double:** **Sinon spy** on `window.fetch`; the backend answer is a **stub** with `cy.intercept` (delayed by 500 ms); dummy Chart.js.
  - Why a spy: here the requests themselves are what we check (how many, which URL), while `fetch` keeps working normally. A spy records the calls without changing the behaviour.
  - Why a delayed stub: the real answer comes from the LLM and takes seconds and is different every time. The fixed, delayed answer makes the «waiting» state visible and the text predictable.
- **Link:** [`frontend-tests/cypress/e2e/dashboard_unit.cy.js`](frontend-tests/cypress/e2e/dashboard_unit.cy.js), `describe('«Get recommendation» button')`, test «calls the backend once per click and shows text and source».

### 3. Integration: page, server and recommendation together

- **Purpose:** key feature across frontend and backend: the real backend serves the real page in a headless browser; «Get recommendation» runs the tool loop and the text appears, «Get temperature» shows the reading served by `/misure` (`22.5 °C`).
- **Type:** integration test, frontend ↔ backend (Playwright, headless Chromium). Not end-to-end: the LLM is replaced by a stub, the MCP tools by `SpyTools` and no broker is used (the readings are put straight into the `Store`).
- **Test double:** **stub** for the LLM (`stub_llm`) and `SpyTools` for the MCP tools (here it only answers); the readings are put into a real `Store` (no broker).
  - Why: everything we wrote is real (page, HTTP API, store, tool loop). Only the external systems are replaced: the school LLM is slow, needs a key and answers differently each time, and the broker would need the board.
- **Link:** [`tests/test_integration_frontend_backend.py`](tests/test_integration_frontend_backend.py#L42), `test_click_get_recommendation_shows_text`.

## Backend tests

| # | Purpose | Type | Test double and why | Link |
|---|---|---|---|---|
| 4 | tool loop: tool call, then final answer; first prompt without readings; stops after 5 LLM calls; LLM down → rule-based text | unit | stubs `stub_llm` and `llm_down`, spies `SpyTools`, `seen` wrapper and `llm_never_done`: the orchestrator alone, no network | [`test_unit_tool_loop.py`](tests/test_unit_tool_loop.py) |
| 5 | MCP client and MCP server: `tools/list`, `tools/call`, limit of 100 readings | integration | none: real server as subprocess over stdio, readings in a temporary file | [`test_integration_mcp.py`](tests/test_integration_mcp.py#L12) |
| 6 | `parse_payload`: firmware payloads, number as text, invalid messages ignored (also `NaN`, infinity, `true`) | unit | none: a pure function | [`test_unit_payload.py`](tests/test_unit_payload.py) |
| 7 | `Store`: pairing of temperature and humidity, only the last 100 readings, 10-min average | unit | stub `StubClock`: timestamps and periods are exact without waiting 10 minutes | [`test_unit_store.py`](tests/test_unit_store.py) |
| 8 | `load_settings`: environment over files, later file wins, empty value = default, types | unit | none: the environment is passed as a plain dict and the env files are temporary files, so the real environment and `.env` with the key are never read | [`test_unit_settings.py`](tests/test_unit_settings.py) |
| 9 | data path: MQTT message → `parse_payload` → `Store` → `GET /misure` and `/api/history`; readings survive a restart (state file); history older than 48 h dropped (boundary kept), broken files | integration | spy `SpyMqttClient` instead of paho: no broker, the test asserts host, credentials and subscription and calls the callbacks like paho would; stub `StubClock` | [`test_integration_data_path.py`](tests/test_integration_data_path.py#L47) |

## System level

The `compose-test` CI job (`.gitlab-ci.yml`) is the system-level check of the whole stack: it builds and starts `docker compose` (broker + web), waits until the services are up, checks that `/api/history` reports `"mqtt":true`, that a publish with credentials to the broker works and an anonymous one is refused. It runs only when `web/`, `broker/docker/`, `docker-compose.yml` or `.gitlab-ci.yml` change (or on a tag or a manual start) and uses no test double.

## Run locally

Backend tests (Python 3.12):

```
pip install -r web/requirements-test.txt
python -m playwright install chromium     # once, for test 3 (browser)
python -m pytest web/tests -v
```

Frontend tests (Node 20+; the first `npm ci` downloads Cypress):

```
cd web/frontend-tests
npm ci
npm test        # serves web/ on 127.0.0.1:8081 and runs Cypress headless
```

`npx cypress open` (with `npm run serve` in a second terminal) shows the tests in the Cypress window. When started from a VS Code terminal, Cypress may fail with "bad option: --smoke-test": unset `ELECTRON_RUN_AS_NODE` first.
