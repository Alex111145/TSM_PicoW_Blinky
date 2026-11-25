# Design specification: Pico W climate monitor (Group 3)

**Draft for formative feedback.** Group 3: Alessio Gervasini, Person 3, Person 2.
Repository: `group-3/group-3`, folder `design/`. Use cases: [LLM-use-cases.md](LLM-use-cases.md).
MCP diagram of the lesson of 27 Oct (already sent to the professor): [Corrected_Diagram_MCP.pdf](../docs/mcp/Corrected_Diagram_MCP.pdf) and [Roles_MCP.pdf](../docs/mcp/Roles_MCP.pdf). At that time the LLM was Ollama; now it is the school LLM (section 7), the roles are the same.

## 1. System in one paragraph

A Raspberry Pi Pico W reads temperature and humidity from an SHT31 sensor and publishes them over MQTT. A web backend subscribes to these messages, keeps the last 100 readings and serves a dashboard. «Get temperature» shows the last reading without any LLM. «Get recommendation» asks the school LLM for advice; the LLM gets the data only through MCP tools that the backend runs for it (use case UC1). A CI agent selects and runs relevant host-side test suites after branch pushes (use case UC2); deterministic web tests remain a separate gate, and hardware tests remain opt-in.

## 2. Architecture styles, architectural patterns and design patterns

Terminology as in the course slides: **styles** describe the overall organisation, **architectural patterns** are concrete solutions that implement a style, **design patterns** solve a problem inside the code.

### 2.1 Architecture styles

| Style | Where we use it | Why |
|---|---|---|
| **Client-server** (distributed systems) | browser ↔ backend (HTTP/JSON); backend ↔ school LLM (HTTPS, OpenAI-compatible API); MCP client ↔ MCP server (JSON-RPC 2.0 over stdio); Pico W and backend are both clients of the MQTT broker | every interaction is a request from a client to a service that owns the resource; the browser and the LLM never access the data directly |
| **N-tier** (distributed systems) | presentation (browser), application logic (web backend + MCP server), data (readings file `history.json`; in a Docker volume in the target deployment, section 7) | separation of responsibilities: the page can change without touching the data, the data store can change without touching the page |
| **Layered** (code structuring) | backend (`web/app/`): API layer (`main.py`) → application layer (`llm.py`, tool loop, `mcp_client.py`) → data access (`store.py`); firmware: application tasks → drivers (`sensor.c`, McuLib) → Pico SDK | dependencies only go downwards (relaxed layering: a layer may use any lower layer), so lower layers can be tested alone (host tests, fakes). Exception: the MCP server is a separate process; it reuses the statistics functions of `llm.py` and reads `history.json` directly, not through `Store` |
| **Publish-subscribe** (messaging) | Pico W publishes `pico/sensor/temperature` and `pico/sensor/humidity` (JSON, every 10 s); the backend subscribes to `pico/sensor/#` through the Mosquitto broker | decouples the sensor from the web app: the Pico does not know who reads the values; the web app does not depend on the firmware implementation, only on the topic names and the JSON payload |

Note on publish-subscribe: we only use it on the path sensor → backend, not in the whole architecture. Following the course slides we classify it as an architecture style for messaging.

### 2.2 Architectural patterns

| Pattern | Where | Why |
|---|---|---|
| **3-tier** (implements the n-tier style) | presentation tier: `index.html` + JavaScript + Chart.js in the browser; application tier: FastAPI backend with the MCP server as its subprocess; data tier: `history.json` (in a Docker volume in the target deployment) | the three tiers can run on different machines (browser on any device of the LAN); the data tier is a file, not a database server, which is enough for 100 readings |

We do **not** use MVC: the page is a single HTML file that calls the JSON API; there is no separate controller or model in the frontend.

### 2.3 Design patterns

| Pattern | Where | Why |
|---|---|---|
| **Observer** | backend MQTT client: `on_connect`, `on_message`, `on_disconnect` callbacks registered on the paho client (`mqtt_client.py`) | in-process notification when a message arrives. Not the same as publish-subscribe: subject and observer talk directly, there is no broker |
| **Adapter** | `McpTools` (`mcp_client.py`): converts the MCP tool list (`inputSchema`) to the OpenAI `tools=[...]` format and MCP results to text | the LLM API and MCP use different formats; the orchestrator only sees one interface (`definitions()`, `call()`) |
| **Strategy** (passed in by dependency injection) | `Recommender(settings, tools, ask)`: the LLM call (`ask`) and the tools are passed in | the same orchestrator works with the school LLM, Ollama, or test doubles (fake LLM, fake tools) without changing the code |
| **Factory** | `create_app(store, settings, connect, recommender)` | builds the FastAPI app with real or fake parts (tests use `connect=False`, no broker, no MCP, no file) |

**Composition over inheritance.** No class inherits from another one of ours: `Recommender` *has* tools and an `ask` function, the app *has* a store and a recommender. Swapping a part means passing another object with the same methods (an interface by convention).

**Design by contract.**
- `get_latest_readings(n)`: precondition `1 ≤ n ≤ 100` (typed argument, checked by the MCP server, visible to the LLM in the schema); postcondition: at most `n` readings, newest last.
- `Store`: invariant, never more than 100 readings (`deque(maxlen=100)`).
- `Recommender.get()`: postcondition, it always returns a text with `source` = `llm`, `rules` or `none`, also when the LLM or MCP fails.

## 3. C4 level 1: System context

```mermaid
flowchart TB
    user["<b>User</b><br/>[Person]<br/>looks at the room climate<br/>and asks for advice"]
    dev["<b>Developer</b><br/>[Person]<br/>team member"]
    sys["<b>Pico W climate monitor</b><br/>[Software System]<br/>measures temperature and humidity,<br/>shows them and gives recommendations"]
    llm["<b>School LLM</b><br/>[External System]<br/>LiteLLM, qwen3.8:27b<br/>OpenAI-compatible API"]
    gitlab["<b>GitLab</b><br/>[External System]<br/>repository, board, CI/CD pipelines"]

    user -- "views readings, clicks buttons<br/>[HTTP, browser]" --> sys
    sys -- "asks for a recommendation,<br/>gets tool calls / text [HTTPS]" --> llm
    dev -- "pushes code, manages issues" --> gitlab
    gitlab -- "builds and releases the firmware,<br/>runs the tests on the board" --> sys
    gitlab --> agent["CI job: MCP test-selection agent<br/>changed paths → selected test suites"]
    agent --> llm
```

## 4. C4 level 2: Containers

```mermaid
flowchart TB
    user["<b>User</b><br/>[Person]"]
    subgraph system["Pico W climate monitor [Software System]"]
        direction TB
        page["<b>Dashboard page</b><br/>[HTML, JS, Chart.js]"]
        fw["<b>Firmware</b><br/>[C, FreeRTOS, McuLib]<br/>on the Pico W"]
        broker["<b>MQTT broker</b><br/>[Mosquitto 2]"]
        backend["<b>Web backend</b><br/>[Python, FastAPI]<br/>API + orchestrator<br/>+ MCP client"]
        mcp["<b>MCP server</b><br/>[Python, FastMCP]<br/>read-only, no port"]
        store[("<b>Readings store</b><br/>[history.json]")]
    end
    llm["<b>School LLM</b><br/>[External System]"]

    user -- "uses" --> page
    page -- "/misure, /api/history,<br/>/raccomandazione<br/>[HTTP, JSON]" --> backend
    fw -- "JSON every 10 s<br/>[MQTT, WiFi]" --> broker
    broker -- "pico/sensor/#<br/>[MQTT]" --> backend
    backend -- "tools/list, tools/call<br/>[JSON-RPC, stdio]" --> mcp
    backend -- "writes every 10 s" --> store
    mcp -- "reads max. 100" --> store
    backend -- "chat + tools<br/>[HTTPS]" --> llm
```

| Container | Responsibility | Does **not** |
|---|---|---|
| Firmware | read the sensor, check the CRC, publish JSON, reconnect WiFi (MQTT reconnect configurable in flash), hardware watchdog: reset if no publish succeeds for 180 s | know who reads the values |
| MQTT broker | accept authenticated clients, forward messages per topic | store readings |
| Web backend | pair temperature + humidity, keep the last 100 readings, serve the API and the page, run the tool loop | give the LLM direct access to the data |
| MCP server | decide which tools exist and execute them on the last 100 readings | talk to the LLM or to the network |
| Readings store | persist readings across restarts | anything else (a file, not a server) |
| Dashboard page | show chart, last reading, recommendation | call the LLM |

## 5. C4 level 3: Components

One Component diagram per container that contains our own code. The broker is an unchanged Eclipse Mosquitto image, the page is a single HTML file and the MCP server only exposes two tools, so they need no Component diagram.

### 5.1 Web backend

```mermaid
flowchart TB
    page["<b>Dashboard page</b><br/>[Container: HTML, JS]"]
    broker["<b>MQTT broker</b><br/>[Container: Mosquitto 2]"]
    llm["<b>School LLM</b><br/>[External System]"]
    file[("<b>Readings store</b><br/>[Container: history.json]")]
    mcp["<b>MCP server</b><br/>[Container: FastMCP subprocess]<br/>get_latest_readings, assess_climate"]

    subgraph backend["Web backend [Container: Python, FastAPI]"]
        direction TB
        api["<b>HTTP API</b><br/>[Component: main.py, create_app]<br/>/, /misure, /api/history, /raccomandazione"]
        sub["<b>MQTT subscriber</b><br/>[Component: mqtt_client.py]<br/>parses the JSON payload"]
        store["<b>Store</b><br/>[Component: store.py]<br/>pairs T + RH, last 100 readings,<br/>48 h history, saver + aggregator threads"]
        rec["<b>Recommender</b><br/>[Component: llm.py]<br/>tool loop, cache 5 min<br/>(60 s with refresh), rule-based fallback"]
        tools["<b>MCP client</b><br/>[Component: mcp_client.py, McpTools]<br/>Adapter MCP ↔ OpenAI tools"]
        cfg["<b>Settings</b><br/>[Component: config.py]<br/>env variables, .env"]
    end

    page -- "HTTP, JSON" --> api
    broker -- "pico/sensor/# [MQTT]" --> sub
    sub -- "add(values)" --> store
    api -- "reads" --> store
    api -- "get(misure, refresh)" --> rec
    rec -- "definitions(), call()" --> tools
    rec -- "chat + tools [HTTPS]" --> llm
    tools -- "tools/list, tools/call<br/>[JSON-RPC, stdio]" --> mcp
    store -- "save() every 10 s" --> file
    mcp -- "reads, read-only" --> file
    cfg -.-> api
    cfg -.-> sub
    cfg -.-> rec
    cfg -.-> tools
```

| Component | Responsibility | Tests today |
|---|---|---|
| HTTP API | routes, JSON responses, serves the page; built by the factory `create_app` with real or fake parts | end-to-end, `test_e2e_recommendation.py` (Playwright, `connect=False`: no broker, no MCP, no file) |
| MQTT subscriber | observer callbacks of paho, parses the payload, hands the values to the Store | none yet (#18) |
| Store | pairs temperature and humidity into one reading, bounded buffers (invariant: max 100 readings), aggregation every 10 min, persistence | none yet (#18) |
| Recommender | orchestrator: runs the tool loop (max 5 LLM calls), caches the answer, always returns a text (`llm`, `rules`, `none`) | unit, `test_unit_tool_loop.py` (fake LLM, fake tools) |
| MCP client | starts the MCP server, converts schemas and results (Adapter) | integration, `test_integration_mcp.py` (real MCP server) |
| Settings | reads the configuration once; no secret in the code or the image | none yet |

### 5.2 Firmware

```mermaid
flowchart TB
    sht["<b>SHT31</b><br/>[Hardware, I²C0]"]
    broker["<b>MQTT broker</b><br/>[Container: Mosquitto 2]"]
    dev["<b>Developer</b><br/>[Person, J-Link RTT / USB]"]

    subgraph fw["Firmware [Container: C, FreeRTOS, McuLib, Pico W]"]
        direction TB
        sensor["<b>Sensor</b><br/>[Component: sensor.c, task 1 s]<br/>reads SHT31 (McuSHT31 driver checks CRC)"]
        mqtt["<b>MQTT publisher</b><br/>[Component: application.c, mqtt_sensor.c]<br/>JSON every 10 s, reconnect"]
        wifi["<b>WiFi</b><br/>[Component: McuLib, CYW43, lwIP]<br/>connects, reconnects"]
        wdt["<b>Watchdog</b><br/>[Component: application.c]<br/>reset if no publish for 180 s"]
        shell["<b>Shell</b><br/>[Component: shell.c]<br/>status, settings"]
        cfg["<b>Settings in flash</b><br/>[Component: McuMinINI]<br/>WiFi + MQTT configuration"]
        led["<b>LEDs</b><br/>[Component: leds.c, blinky.c]"]
    end

    sht -- "I²C" --> sensor
    mqtt -- "Sensor_GetTemperature(),<br/>Sensor_GetHumidity()" --> sensor
    mqtt -- "TCP" --> wifi
    wifi -- "MQTT 1883" --> broker
    wdt -- "last successful publish" --> mqtt
    shell --> cfg
    mqtt --> cfg
    wifi --> cfg
    dev -- "commands" --> shell
```

On-target tests (CTest + JRun) cover the LED, Sensor and DNS (WiFi) components on the board.

### 5.3 Code level: only the recommendation

A code-level diagram is only useful where it says something about our own code. We keep one, for the recommendation, because there the patterns of section 2.3 (Adapter, Strategy with dependency injection, test doubles) are our design and not a library's. The data path of the backend is fully described by the Component diagram above.

```mermaid
classDiagram
    class Recommender {
        -settings
        -tools : McpTools
        -ask : function
        -cached : dict
        +get(misure, refresh) dict
    }
    class run_tool_loop {
        <<function>>
        +run_tool_loop(settings, tools, ask) tuple
    }
    class McpTools {
        -session : ClientSession
        +start(stack)
        +definitions() list
        +call(name, arguments) str
    }
    class ask_llm {
        <<function>>
        +ask_llm(settings, messages, tools) message
    }
    class rule_based {
        <<function>>
        +rule_based(summary) str
    }
    class MCPServer {
        <<FastMCP>>
        +get_latest_readings(n) dict
        +assess_climate() dict
    }
    class FakeTools {
        <<test double>>
    }
    Recommender --> run_tool_loop : uses
    Recommender --> rule_based : fallback
    run_tool_loop --> McpTools : tools.call()
    run_tool_loop --> ask_llm : ask()
    McpTools ..> MCPServer : JSON-RPC over stdio
    FakeTools ..|> McpTools : same methods
```

## 6. Sequence diagram: «Get recommendation» (process view)

```mermaid
sequenceDiagram
    actor U as User
    participant P as Dashboard page
    participant B as Backend
    participant C as MCP client
    participant S as MCP server
    participant F as history.json
    participant L as School LLM

    U->>P: click «Get recommendation»
    P->>B: GET /raccomandazione<br/>?refresh=true
    alt answer younger than 60 s
        B-->>P: cached answer
    else
        B->>L: prompt + tool definitions (no readings)
        L-->>B: tool_call assess_climate()
        B->>C: call(assess_climate)
        C->>S: tools/call (JSON-RPC, stdio)
        S->>F: read last 100 readings
        Note over S,F: file saved every 10 s: readings up to 10 s old
        F-->>S: readings
        S-->>C: statistics + assessment
        C-->>B: result (text)
        B->>L: messages + tool result
        L-->>B: final text
        Note over B,L: steps repeat until the final text, at most 5 LLM calls
        B-->>P: {"text", "source": "llm", "tools_used"}
    end
    P-->>U: recommendation next to the chart
    Note over B,L: LLM or MCP error, timeout or 5 calls reached:<br/>rule-based text, "source": "rules"
```

The backend is the orchestrator: it runs the tool loop and is the only part that talks to the LLM and to the MCP server.

Sensor path, for completeness: the firmware sensor task reads the SHT31 every 1 s; the MQTT task publishes the last values every 10 s to `pico/sensor/temperature` and `pico/sensor/humidity`; the broker forwards them to the backend, which pairs them and adds them to the store.

## 7. Deployment and technology stack (physical view)

**Deployment** with Docker Compose (#40, done; tested with the real Pico W on 16 Nov): `docker compose up --build` starts `mosquitto` and `web`; the only input is `.env`. `web` starts only when the broker is healthy (`depends_on: condition: service_healthy`). The MCP server stays a subprocess of `web` (stdio transport), so it needs no container and no port. A separate `mcp-server` container, as first planned in T24, would need the HTTP transport of MCP inside the Docker network. For development without Docker, Mosquitto can run as a service on the laptop and the backend with `python web/server.py` (see `broker/README.md`, `web/README.md`).

```mermaid
flowchart LR
    subgraph lan["Local network (WiFi)"]
        pico["<b>Pico W</b> + SHT31 + J-Link<br/>firmware .uf2"]
        browser["<b>Browser</b><br/>any device in the LAN"]
        subgraph host["Laptop: Docker Engine"]
            mosq["<b>mosquitto</b><br/>eclipse-mosquitto:2<br/>port 1883 published (for the Pico)"]
            web["<b>web</b><br/>Python 3, FastAPI, uvicorn<br/>port 8080 published<br/>MCP server = subprocess inside, no port"]
            vol[("volume <b>web-data</b><br/>history.json")]
            env["env_file .env<br/>LLM_API_KEY, MQTT credentials<br/>(not in the image, not in git)"]
        end
    end
    llm["<b>School LLM</b><br/>LiteLLM, HTTPS"]

    pico -- "MQTT 1883" --> mosq
    mosq -- "MQTT (Docker network)" --> web
    web --- vol
    env -.-> web
    browser -- "HTTP 8080" --> web
    web -- "HTTPS 443" --> llm
```

- Published ports: only **1883** (needed by the Pico on the LAN) and **8080** (dashboard). The MCP server has no port at all.
- `web-data` is a named volume mounted on `/data`. On the first start the volume is empty, so Docker copies the image's `/data` into it, including its owner (the non-root user `app`); from then on the volume hides the image's directory and the readings survive `docker compose down` and rebuilds (only `down -v` deletes them).
- The broker has no password file on the host: at start it creates its user from `MQTT_USER` / `MQTT_PASS` (`mosquitto_passwd`), owner `mosquitto`, mode 0700. Anonymous clients are refused.
- Broker credentials and the LLM key come from environment variables, never from the image or the repository.
- If the school LLM is down, the app keeps working with the rule-based recommendation; Ollama can replace it offline.

CI/CD infrastructure:

```mermaid
flowchart LR
    push["git push / tag vX.Y.Z"] --> gl["GitLab pipeline"]
    gl --> build["<b>build</b> (Docker-in-Docker runner)<br/>Ubuntu 24.04, arm-none-eabi-gcc,<br/>Pico SDK 2.1.1, CMake/Ninja, Doxygen<br/>→ .uf2 + docs"]
    gl --> ontarget["<b>test-on-target</b><br/>self-hosted runner pico-board,<br/>laptop with Pico W + J-Link,<br/>runs only if PICO_RUNNER=1<br/>CTest + JRun, Unity tests"]
    gl --> webtest["<b>web-test</b><br/>pytest + Playwright, JUnit report"]
    gl --> webbuild["<b>web-build</b><br/>builds the web image (#41)"]
    gl --> compose["<b>compose-test</b> (Docker-in-Docker)<br/>docker compose up --wait,<br/>API + MQTT auth checks"]
    gl --> agent["<b>smart-test-agent</b> (#42)<br/>MCP tools + path guardrails,<br/>selects host-side test suites"]
    agent --> llm["<b>School LLM</b><br/>test-suite selection"]
    build --> release["<b>deploy / pages</b> (tags)<br/>package registry, release, GitLab Pages"]
```

| Layer | Technology |
|---|---|
| Hardware | Raspberry Pi Pico W (RP2040 + CYW43 WiFi), SHT31 on I²C0 (GP16/GP17), SEGGER J-Link EDU Mini |
| Firmware | C, FreeRTOS, McuLib (SHT31, MQTT client on lwIP, shell, RTT), Pico SDK 2.1.1, CMake + Ninja |
| Firmware tests | Unity + CTest; host tests of the helpers in `firmware-min` (conversion, CRC, payload); on-target tests of `firmware/` with JRun (Led, Sensor, DNS) |
| Messaging | MQTT 3.1.1, Eclipse Mosquitto 2, user + password |
| Backend | Python 3, FastAPI, uvicorn, paho-mqtt 2, MCP Python SDK (FastMCP), JSON file store |
| Frontend | HTML + JavaScript, Chart.js 4 |
| LLM | school LiteLLM (`qwen3.8:27b`), OpenAI-compatible chat completions with tools; Ollama `qwen3.5:9b` offline |
| Web tests | pytest, Playwright (headless Chromium), fakes for LLM and MCP tools |
| CI test selection | Python MCP server/client, school LLM, fixed allowlisted suite runner, path-based guardrails and all-suite fallback |
| Containers / CI | Docker (build image, web image), Docker Compose (#40), GitLab CI (Docker-in-Docker runner; self-hosted runner `pico-board` for the on-target tests), GitLab Pages, Package Registry |

## 8. Kruchten 4+1 used as a checklist

| View | Question | Covered by |
|---|---|---|
| Logical | which parts and classes, how they relate | C4 levels 2 and 3 (sections 4, 5), one code diagram (5.3), patterns (section 2), MCP roles diagram (`docs/mcp/`) |
| Process | what happens at runtime | sequence diagram «Get recommendation» + sensor path (section 6) |
| Development | how the code is organised | monorepo: `firmware/` (firmware that runs on the board), `firmware-min/` (minimal prototype, its helpers are host-tested), `web/` (`app/`, `mcp_server/`, `tests/`), `broker/`, `cicd/`, `docs/`, `design/` (this document), `tools/`; layers in section 2.1 |
| Physical | where things run, which ports, Docker or not | deployment and tech stack (section 7) |
| Scenarios (+1) | what the users do | [LLM-use-cases.md](LLM-use-cases.md) (UC1, UC2) and the user stories on the GitLab board |

## 9. Critical assessment: MCP and the agent are overkill here

- **UC1 without MCP:** the backend already has the last 100 readings. It could compute the statistics and put them into one prompt: one LLM call instead of two or more, no subprocess, no protocol, and the same answer. With MCP the answer takes longer and depends on a shared LLM that is sometimes slow or returns `503`.
- **When MCP would be worth it:** many data sources or tools, several LLM applications or external agents reusing the same tools, or tools that must stay under the control of their owner (the MCP server decides what is exposed).
- **UC2 without an agent:** GitLab `rules: changes` already selects jobs by folder, deterministically and for free. The agent complements rather than replaces those deterministic gates: `web-test` still runs for every web change (especially on `main`), while the agent selects the host-side suites on branch pushes. Unknown paths and every `main` push run all agent-managed suites; only explicitly recognized documentation-only changes can skip them. This is a deliberate trade-off: the agent adds cost, latency and non-deterministic choices, so required suites are enforced from path mappings. If the LLM is unavailable or returns an invalid response, the agent uses its precomputed changed-file list to run required suites; it runs all suites only when diff retrieval fails or the scope is unknown. Web tests intentionally run both in the agent and in the deterministic `web-test` gate before `web-image-publish`.
- **When the agent would be worth it:** a large monorepo with many slow or flaky suites, where choosing tests from the content of a change (not only its folder) saves real time.
- **Why we still do it:** it is the learning goal of the course (MCP, tool loop, agents); we kept it small, read-only and with fallbacks so the app works without the LLM.
