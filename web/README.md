# web

FastAPI server that subscribes to the Pico's MQTT topics, keeps the readings in memory and serves them over HTTP together with the dashboard page and an LLM recommendation. The LLM gets the readings only through an MCP server (tool loop). Tickets T8, T9, T10, T21, T22, T23. Owner: Person 3.

```
Pico W --MQTT--> Mosquitto :1883 --MQTT--> web app :8080 --HTTP/JSON--> browser (index.html + Chart.js)
                 (broker/)                 (this folder)
                                             |  |  writes history.json (last 100 readings)
                                             |  +--MCP over stdio--> MCP server (mcp_server/, subprocess, no port)
                                             |                         reads history.json, read-only
                                             +--HTTPS--> school LLM (LiteLLM, qwen3.8:27b; or Ollama offline), OpenAI-compatible
```

## Run

Python 3.12 (3.10+ should work).

```
pip install -r web/requirements.txt
python web/server.py            # or: cd web && uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Open http://localhost:8080 (API docs: http://localhost:8080/docs). A broker must be running (see `broker/README.md`); without it the server still starts, the broker pill stays red and it keeps retrying every 1–10 s. The server starts the MCP server itself, nothing else to run.

## Run with Docker

`docker-compose.yml` in the repository root starts the broker and the web app. The MCP server runs inside the web container (subprocess, no port), so it needs no service of its own.

1. Copy `.env.example` to `.env` (repository root) and fill in `LLM_API_KEY`, `MQTT_USER` and `MQTT_PASS` (the broker in docker-compose creates its user from these two values at start, see `broker/README.md`, section "Run with Docker"). `MQTT_HOST` is set by docker-compose.
2. Start:
   ```
   docker compose up --build
   ```
3. Open http://localhost:8080. The Pico uses the IP of this PC as broker, port 1883.

| Service | Image | Published port | Data |
|---|---|---|---|
| `mosquitto` | `eclipse-mosquitto:2.0.20` | 1883 (for the Pico) | config and password file mounted from `broker/docker/` (see `broker/README.md`) |
| `web` | built from `web/Dockerfile` (`python:3.12-slim`, runs as an unprivileged user) | 8080 (dashboard) | `history.json` in the volume `web-data` (`STATE_FILE=/data/history.json`) |

`docker compose down` stops everything; the readings stay in the volume (`docker compose down -v` deletes them). No secret is in the image or in git: `.env` is read when the container starts.

## Configuration

Environment variables (see `.env.example`). Without them, the values are read from `.env` in the repo root, then from `broker/broker_credentials.env`. Empty values count as not set.

| Variable | Default | Meaning |
|---|---|---|
| `MQTT_HOST` | `localhost` | broker host (`mosquitto` inside docker-compose) |
| `MQTT_PORT` | `1883` | broker port |
| `MQTT_USER`, `MQTT_PASS` | — | broker user (the broker refuses anonymous clients) |
| `MQTT_TOPIC` | `pico/sensor/#` | topics of the firmware |
| `STATE_FILE` | `web/history.json` | readings saved here every 10 s, reloaded at start; the MCP server reads the readings from it (use a volume in Docker) |
| `HTTP_HOST`, `HTTP_PORT` | `0.0.0.0`, `8080` | only for `python web/server.py` |
| `LLM_BASE_URL` | `https://litellm.kube-ext.isc.heia-fr.ch/v1` | OpenAI-compatible API: the school LLM, or Ollama offline (`http://localhost:11434/v1`, `http://ollama:11434/v1` in docker-compose) |
| `LLM_MODEL` | `qwen3.8:27b` | model name; must support tool calling (Ollama: e.g. `qwen3.5:9b`) |
| `LLM_API_KEY` | — | key for the school LLM, only in `.env` or the environment, never in git; empty for Ollama |
| `LLM_TIMEOUT` | `60` | seconds per LLM call; the school LLM can be slow at peak hours, Ollama needs longer for the first call while it loads the model |

## LLM recommendation (MCP tool loop)

`GET /raccomandazione` runs a tool loop in the backend (`app/llm.py`, `run_tool_loop`):

1. The backend sends the system prompt and the tool definitions (from `tools/list`) to the LLM. The prompt contains no readings.
2. The LLM answers with a tool call (name + JSON arguments) or with the final text.
3. The backend runs each tool call through the MCP client (`tools/call`) and sends the result back to the LLM as a `tool` message.
4. Steps 2–3 repeat until the final text, at most 5 LLM calls. Every step is logged.

The LLM never reaches the MCP server or the readings by itself: only the backend opens connections. If the LLM or the MCP server is not available, there is a timeout, or there is no final text after 5 calls, the backend writes a rule-based text from the same assessment (temperature cold … hot, humidity very dry … very humid; `"source": "rules"`), so the page always shows a recommendation. The answer is cached for 5 minutes. The page asks with `?refresh=true` (button «Get recommendation»), which calls the LLM again only if the last answer is older than 60 s (cooldown); otherwise it returns the last answer. So repeated clicks cannot flood the shared school LLM.

### MCP server (`mcp_server/`)

Python MCP SDK (`FastMCP`), JSON-RPC 2.0 over stdio. The backend starts it as a subprocess (`python -m mcp_server`, working directory `web/`) and connects at start-up; it has no port, so it cannot be reached from outside. It only reads the state file (`STATE_FILE`), never more than the last 100 readings.

| Tool | Arguments | Result |
|---|---|---|
| `get_latest_readings` | `n`: integer 1–100, default 10 | `{"count", "readings": [{"temperature", "humidity", "minutes_ago"}, ...]}`, newest last |
| `assess_climate` | — | `{"summary": {now, avg, min, max, trend for temperature and humidity}, "temperature_assessment", "humidity_assessment", "advice"}` (ideal 20–24 °C, 40–60 %RH) |

Try it without the backend: `cd web && npx @modelcontextprotocol/inspector python -m mcp_server`.

Setup: put your key for the school LLM in `.env` in the repo root (`LLM_API_KEY=...`, see `.env.example`); URL and model are the defaults. The school LLM is shared: slow at peak hours and sometimes `503`, then the rules answer.

Offline with [Ollama](https://ollama.com): `ollama pull qwen3.5:9b`, then in `.env` `LLM_BASE_URL=http://localhost:11434/v1` and `LLM_MODEL=qwen3.5:9b`, no key. An answer takes 2 LLM calls (≈15 s warm on a laptop, more the first time while the model loads).

## Interfaces

### Input: MQTT (published by the Pico every ≈10 s)

| Topic | Payload |
|---|---|
| `pico/sensor/temperature` | `{"temperature": 25.65, "unit": "°C"}` |
| `pico/sensor/humidity` | `{"humidity": 43.63, "unit": "%"}` |

Only the numeric field is used, `unit` is ignored. Temperature and humidity arrive as separate messages; the server pairs them into one reading as soon as both are there. Messages that are not JSON or have no finite numeric field (e.g. `NaN`, infinity, `true`) are ignored.

Test without a Pico:

```
mosquitto_pub -h localhost -u USER -P PASS -t pico/sensor/temperature -m '{"temperature": 22.5}'
mosquitto_pub -h localhost -u USER -P PASS -t pico/sensor/humidity    -m '{"humidity": 45.0}'
```

### Output: HTTP

| Endpoint | Answer |
|---|---|
| `GET /misure` | up to 100 readings, oldest first: `[{"temperature": 24.8, "humidity": 45.1, "ts": 1790000000.0}, ...]` (`ts` = Unix time in s). Empty list `[]` when nothing was received yet. |
| `GET /api/history` | `{"mqtt": true, "period_s": 600, "now": ..., "next_update": ..., "last_rx": ..., "history": [{"temperature", "humidity", "ts", "samples"}, ...]}` — 10-min averages, max 288 points (48 h); `mqtt` = connected to the broker; `last_rx` is `null` before the first reading. |
| `GET /raccomandazione` | `{"text": "...", "source": "llm", "model": "qwen3.8:27b", "tools_used": ["assess_climate"], "generated_at": ..., "summary": {"readings", "minutes", "temperature": {"now", "avg", "min", "max", "trend"}, "humidity": {...}}}` — `source` is `llm`, `rules` (LLM or MCP not available) or `none` (no readings yet, `summary` is `null`); `tools_used` = MCP tools the LLM called. Cached 5 min; `?refresh=true` asks again if the last answer is older than 60 s. |
| `GET /` | dashboard page (HTML): chart, button «Get temperature» (`/misure`, no LLM), button «Get recommendation» (`/raccomandazione?refresh=true`); the LLM is called only on click |
| `GET /docs` | OpenAPI documentation (generated by FastAPI) |
| anything else | `404` |

All responses have `Cache-Control: no-store`. The paths and the JSON format must stay the same: the page, the tests and the Pico dashboard link depend on them.

## For CI/CD and Docker

- **Install / build:** `pip install -r web/requirements.txt`. No compile step.
- **Start command in a container:** `uvicorn app.main:app --host 0.0.0.0 --port 8080` with working directory `web/` (or `python web/server.py`). Listen on `0.0.0.0`, not `localhost`, so the port can be published.
- **Broker in docker-compose:** `MQTT_HOST=mosquitto` (service name), credentials as environment variables, never copied into the image.
- **MCP server in Docker:** nothing extra. It runs inside the web container as a subprocess of the backend (stdio, no port), so no service, no port mapping and no shared volume are needed.
- **LLM in docker-compose:** the school LLM is the default, only `LLM_API_KEY` must be passed as an environment variable (e.g. `env_file: .env`, never in the image). For offline use one could add a service `ollama` (not part of our `docker-compose.yml`) (image `ollama/ollama`, port 11434, a volume for `/root/.ollama` so the model is downloaded only once) with `LLM_BASE_URL=http://ollama:11434/v1` in the web service. The model must be pulled once: `docker compose exec ollama ollama pull qwen3.5:9b`.
- **No LLM and no MCP in CI:** tests pass test doubles (see `web/web-tests.md`), e.g. `Recommender(settings, tools=spy_tools, ask=stub_llm)`, where `spy_tools` has `definitions()` and `async call(name, args)`, and `stub_llm(settings, messages, tools)` returns an assistant message (`{"tool_calls": [...]}` or `{"content": "..."}`). Without test doubles, an unreachable LLM or MCP server falls back to the rules.
- **Tests without broker:** `create_app(connect=False)` from `app/main.py` gives an app without MQTT, MCP server, background threads or state file. Fill it through a `Store`:

  ```python
  from fastapi.testclient import TestClient   # needs: pip install httpx
  from app.main import create_app
  from app.store import Store

  store = Store()
  store.add({"temperature": 22.5}); store.add({"humidity": 45.0})
  client = TestClient(create_app(store=store, connect=False))
  assert client.get("/misure").json()[0]["temperature"] == 22.5
  ```

  Test files are in `web/tests/` (pytest: unit and integration) and `web/frontend-tests/` (Cypress unit tests of the page). All test cases with purpose, type and test double: [`web-tests.md`](web-tests.md). Run them with `python -m pytest web/tests` (test requirements: `web/requirements-test.txt`) and `cd web/frontend-tests && npm ci && npm test`.
- **Files never in the image or repo:** `.env`, `broker/broker_credentials.env`, `web/history.json`.

## Code

| File | Content |
|---|---|
| `app/main.py` | FastAPI app and endpoints, `create_app()` |
| `app/store.py` | readings in memory: pairing temperature/humidity, cap 100, 10-min averages, save/load |
| `app/mqtt_client.py` | MQTT subscription, payload parsing |
| `app/llm.py` | `/raccomandazione`: tool loop (orchestrator), LLM call, summary, assessment, rule-based fallback, cache |
| `app/mcp_client.py` | MCP client: starts the MCP server, `tools/list`, `tools/call` |
| `mcp_server/` | MCP server with the tools `get_latest_readings` and `assess_climate` (reads the state file) |
| `app/config.py` | settings from environment / env files |
| `server.py` | starts uvicorn |
| `index.html` | dashboard (Chart.js), polls `/api/history`; buttons «Get temperature» and «Get recommendation» |
