import argparse
import base64
import getpass
import os
import subprocess
import sys
from urllib.parse import quote

import requests

LABELS = {
    "embedded": "#1f75cb",
    "web": "#108548",
    "test": "#9e5cc2",
    "ci-cd": "#e9be74",
    "design": "#6699cc",
    "chore": "#737278",
    "priority::high": "#5843ad",
    "priority::medium": "#6699cc",
    "priority::low": "#c1c1c1",
    "severity::high": "#dd2b0e",
    "severity::medium": "#ed9121",
    "severity::low": "#e9be74",
    "Backlog": "#c1c1c1",
    "Planned": "#6699cc",
    "Doing": "#428bca",
    "Done": "#8fbc8f",
    "Verified": "#108548",
    "In Progress": "#6699cc",
    "In Review": "#8fbc8f",
    "blocked": "#5843ad",
}

BOARD_LISTS = ["Backlog", "Planned", "Doing", "Done", "Verified"]

MILESTONES = {
    "v0.1-mvp": "Embedded MVP: SHT3x + WiFi + MQTT end-to-end, minimal data link (phases 2-5).",
    "v0.2-web": "Web app: chart + LLM recommendation on real data (phase 7).",
    "v1.0-submission": "Hand-in: design, tests and CI/CD green on main (phases 8-12).",
}

MILESTONE_DUE = {"v0.1-mvp": "2026-10-02", "v0.2-web": "2026-11-06", "v1.0-submission": "2026-12-05"}

DUE = {
    "1": "2026-10-02", "2": "2026-10-02", "3": "2026-10-02", "4": "2026-10-02", "5": "2026-10-02",
    "6": "2026-10-02", "6b": "2026-10-02", "6c": "2026-10-02", "7": "2026-09-25",
    "8": "2026-10-16", "10": "2026-10-30", "9": "2026-11-06",
    "11": "2026-10-16", "13": "2026-10-23", "13b": "2026-11-06", "11b": "2026-12-02", "19": "2026-11-27",
    "16": "2026-10-16", "12": "2026-11-30", "15": "2026-11-30", "14": "2026-12-02", "17": "2026-11-27",
    "18": "2026-12-02",
    "20": "2026-12-02", "21": "2026-11-06", "22": "2026-11-06", "23": "2026-11-06", "24": "2026-11-30",
    "25": "2026-12-02", "26": "2026-11-20", "27": "2026-12-02", "28": "2026-12-02", "29": "2026-12-05",
}

BRANCHES = ["embedded-mvp", "web-mvp", "docs-design", "tests-cicd"]

TICKETS = [
    ("1", "Toolchain setup (VS Code/CMake/Ninja/J-Link)", "1", "local", "all", "chore", "high", "v0.1-mvp", "In Progress",
     ["VS Code + Pico extension, CMake, Ninja, GNU Arm, J-Link software installed on every laptop",
      "`cmake --preset Release` builds TSM_PicoW_Sensor", "J-Link Commander finds the RP2040"]),
    ("2", "Build/flash course base project", "2", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["Release build without errors", "flash via J-Link: Verify successful", "logs visible on RTT and USB-CDC shell"]),
    ("3", "SHT3x driver + I2C read verification", "3", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["sensor found at I2C 0x44", "plausible values (room temperature, humidity 20-80 %RH)", "CRC checked"]),
    ("4", "WiFi setup (credentials in flash via shell, reconnect)", "4", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["credentials set from the USB-CDC shell, never in the code", "IP assigned after reboot", "automatic reconnect"]),
    ("5", "Local MQTT broker (Mosquitto + auth) install/test", "5", "web-mvp", "3", "web", "medium", "v0.2-web", "done",
     ["anonymous clients refused", "mosquitto_sub with user/password receives the Pico readings", "password file not committed"]),
    ("6", "MQTT client firmware - publish readings", "5", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["publishes pico/sensor/temperature and pico/sensor/humidity", "reconnects after broker restart"]),
    ("6b", "Minimal server + link with mini chart", "5-7", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["GET /misure returns the last 100 readings as JSON", "GET /api/history returns 10-min averages for 48 h", "Chart.js page"]),
    ("6c", "Firmware reliability (McuLib fixes, FreeRTOS freeze, watchdog)", "5", "embedded-mvp", "1", "embedded", "high", "v0.1-mvp", "done",
     ["no freeze in a long run", "watchdog reboots the board if it stops publishing"]),
    ("7", "GitLab project, board, labels, milestones, first push", "6", "admin", "1", "chore", "high", "v0.1-mvp", "In Progress",
     ["project, members, board, labels, milestones and tickets created", "existing code pushed on embedded-mvp", "tag v0.1-mvp after review"]),
    ("8", "Backend + MQTT client + GET /misure", "7", "web-mvp", "3", "web", "high", "v0.2-web", "In Progress",
     ["decision: extend server.py or move to FastAPI", "GET /misure keeps the same JSON format", "broker host and credentials from environment variables"]),
    ("9", "Frontend HTML/JS + Chart.js", "7", "web-mvp", "3", "web", "medium", "v0.2-web", "In Progress",
     ["chart of temperature and humidity", "recommendation box next to the chart", "Pico/broker status visible"]),
    ("10", "GET /raccomandazione (LLM) + shown next to chart", "7", "web-mvp", "3", "web", "medium", "v0.2-web", "todo",
     ["prompt built from the last readings", "API key only in .env (listed in .env.example without value)", "text shown on the page"]),
    ("11", "Block diagram + responsibilities (design v1)", "8", "docs-design", "2", "design", "medium", "v1.0-submission", "todo",
     ["SHT3x - Pico W - WiFi - MQTT - web server - browser (+ LLM)", "2-3 lines per block", "brought to the formative feedback"]),
    ("11b", "Final design (C4 + deployment + sequence) after feedback", "8", "docs-design", "2", "design", "medium", "v1.0-submission", "In Review",
     ["uses the terminology of the Software Architecture course", "feedback of the formative session applied"]),
    ("12", "Dockerfile + docker-compose (web + Mosquitto)", "9", "tests-cicd", "3", "ci-cd", "medium", "v1.0-submission", "todo",
     ["docker compose up starts web + broker", "password file mounted, not copied into the image", "web reaches the broker as 'mosquitto'"]),
    ("13", "Embedded unit tests Unity/CTest (conversion, CRC, payload)", "10", "tests-cicd", "2", "test", "medium", "v1.0-submission", "todo",
     ["~4 tests in firmware/src/tests", "preset Test builds and ctest passes"]),
    ("13b", "Embedded tests executed on the board (CTest + J-Link)", "10", "tests-cicd", "2", "test", "medium", "v1.0-submission", "todo",
     ["the same tests run on the Pico W through J-Link", "result reported by CTest"]),
    ("14", "Web tests (pytest, ~4 tests of the required types)", "10", "tests-cicd", "3", "test", "medium", "v1.0-submission", "In Progress",
     ["~4 tests of the types given in the course", "run in the CI test stage"]),
    ("15", "CI/CD web pipeline (build/test/deploy)", "11", "tests-cicd", "2", "ci-cd", "high", "v1.0-submission", "todo",
     ["stages build, test, deploy", "green on a clean commit", "jobs run only on web/** changes"]),
    ("16", "CI/CD embedded pipeline (build/deliver/test)", "11", "tests-cicd", "4", "ci-cd", "high", "v1.0-submission", "done",
     ["build with preset Release", ".uf2/.elf as pipeline artifact", "test stage runs ctest"]),
    ("17", "Align embedded pipeline / on-target tests to Software Evolution", "12", "main", "1", "ci-cd", "low", "v1.0-submission", "blocked",
     ["follows the Software Evolution labs (self-hosted runner on the board)"]),
    ("18", "README (build, flash, run, configure) + .env.example", "-", "each branch", "2", "chore", "medium", "v1.0-submission", "todo",
     ["a new member can build, flash and run everything from the README", "no secret in the repo"]),
    ("19", "Final demo checklist + return the kit by the exam date", "-", "-", "1", "chore", "low", "v1.0-submission", "todo",
     ["demo checklist tested once end-to-end", "kit returned"]),
    ("20", "MCP design: corrected diagram + roles (send to the prof)", "8", "docs-design", "1", "design", "high", "v1.0-submission", "In Progress",
     ["`docs/mcp/Corrected_Diagram_MCP.pdf` and `docs/mcp/Roles_MCP.pdf` on `main`", "diagram sent to the prof for formative feedback",
      "the LLM box shows the LLM we really use (school LLM or Ollama)", "feedback applied, then reused in the final design (T11b, T28)"]),
    ("21", "MCP server: typed tools on the last 100 readings (not public)", "7", "web-mvp", "3", "web", "high", "v0.2-web", "todo",
     ["tool `get_latest_readings(n)` (n at most 100) with typed arguments and a clear description",
      "the store can only return the last 100 readings; the web app does not depend on how they are stored",
      "answers `tools/list` and `tools/call` (JSON-RPC 2.0, stdio or HTTP); read-only, the LLM never writes SQL",
      "not reachable from outside the docker-compose network"]),
    ("22", "Backend: MCP client + orchestrator (tool loop) with the school LLM", "7", "web-mvp", "3", "web", "high", "v0.2-web", "todo",
     ["school LLM (OpenAI-compatible endpoint, model `qwen3.8:27b`); key only in `.env` / environment, never in the frontend or in git",
      "the prompt does not contain the readings: prompt + tool definitions from `tools/list`, no MCP URL sent (backend-managed MCP)",
      "each `tool_calls` executed through the MCP client (`tools/call`), result sent back; loop until the final answer or the iteration limit",
      "timeout and error handling (503, 32k context): rule-based fallback"]),
    ("23", "Frontend: «Get temperature» baseline + second button «Get recommendation»", "7", "web-mvp", "3", "web", "medium", "v0.2-web", "todo",
     ["baseline button «Get temperature»: pulls the last readings with `GET /misure`, no LLM",
      "second button «Get recommendation»: one click = one backend request that starts the LLM call",
      "no chat, no web push: the page pulls only when the user clicks",
      "loading state while the tool loop runs; the browser never talks to the LLM or to the MCP server"]),
    ("24", "Docker: MCP server service + school LLM config in docker-compose", "9", "tests-cicd", "3", "ci-cd", "medium", "v1.0-submission", "todo",
     ["services web and mosquitto only: the MCP server runs as a stdio subprocess of the web container (no separate mcp-server container, no own Dockerfile)", "only web (and mosquitto for the Pico) publish ports; the MCP server has no port at all",
      "LLM URL, model and key from `.env` (`env_file`); `.env.example` lists them without values", "`docker compose up`: both buttons work"]),
    ("25", "Agent in CI: after each commit choose the tests to run", "11", "tests-cicd", "2", "ci-cd", "medium", "v1.0-submission", "todo",
     ["trigger: every push (first job of the pipeline)", "goal + tools (MCP if possible): changed files, list of test suites, run one suite",
      "runs only the frontend / backend / firmware suites it chose, evaluates the failures and writes a final report in the job log",
      "guardrails: max turns, no tool that changes the code; on error or 503 all tests run"]),
    ("26", "Tests for MCP and the tool loop (unit, integration, end-to-end)", "10", "tests-cicd", "3", "test", "medium", "v1.0-submission", "done",
     ["unit: orchestrator with a fake LLM (tool call, then final answer; iteration limit)",
      "integration: MCP client against the real MCP server (`tools/list`, `tools/call`, 100-readings limit)",
      "end-to-end: click on «Get recommendation» shows a text", "`web/tests/README.md` says which test is unit, integration and end-to-end; run in CI"]),
    ("27", "Critical assessment: why MCP + agent are overkill here", "8", "docs-design", "2", "design", "low", "v1.0-submission", "In Review",
     ["2-3 lines: what MCP solves here, why the readings in the prompt or a plain `GET` would be enough, cost (tokens, latency, one more service)",
      "2-3 lines: why an agent instead of an LLM call, fixed `rules: changes` or a cron job, and when it would be a good fit (trigger + memory)",
      "short, no report: every member can defend it at the exam"]),
    ("28", "Design spec: architecture styles + design pattern of MCP", "8", "docs-design", "2", "design", "medium", "v1.0-submission", "In Review",
     ["C4 diagrams show MCP server, MCP client, orchestrator, LLM and agent (who does what)",
      "architecture styles named: client-server, publish-subscribe (MQTT) / observer, ...",
      "answer to «What design pattern(s) does MCP implement?» after the Software Architecture lesson", "sent early to the prof for formative feedback"]),
    ("29", "Process: conventional commits + user stories on the board (from 27 Oct)", "-", "each branch", "all", "chore", "high", "v1.0-submission", "In Progress",
     ["every commit from 27 Oct follows Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `ci:`, `chore:`) and names the ticket",
      "each feature ticket has a user story («As a ... I want ... so that ...»)", "tickets moved on the board: Open -> In Progress -> In Review -> Closed"]),
]

EMB = ("Raspberry Pi Pico W on the TSM board, SHT31 sensor on I2C (GP16/GP17), J-Link probe", "FreeRTOS")
PC = ("Windows 11 laptop, Python 3, Mosquitto broker on the same LAN as the Pico", "Windows 11")
DEV = ("Every team laptop: VS Code + Pico extension, CMake, Ninja, GNU Arm toolchain, pico-sdk, J-Link", "Windows 11 / macOS / Linux")
CI = ("GitLab CI on gitlab.switch.ch, Docker image of the course (ARM toolchain + pico-sdk)", "Linux runner")
DOCS = ("Course templates, draw.io / C4 notation, GitLab repository", "-")

DETAILS = {
    "1": dict(sev="high", build="TSM_PicoW_Sensor (course project), preset Release", env=DEV,
              steps=["Install VS Code with the Raspberry Pi Pico extension.", "Install CMake, Ninja, GNU Arm toolchain and the J-Link software + USB drivers.",
                     "Run `cmake --preset Release` and `cmake --build build/Release` in the course project.", "Open J-Link Commander with the board connected and run `connect`."],
              observed="Toolchain installed and verified on Person 1's laptop (build OK, J-Link finds the RP2040). The other laptops still have to be set up.",
              analysis="Every member needs the same toolchain versions, otherwise builds differ between laptops and the CI image. The versions used are listed in the README.",
              repro="always, on every laptop", summary="Each member ticks the checklist once the build and the J-Link connection work on their own laptop."),
    "2": dict(sev="high", build="TSM_PicoW_Sensor.uf2 / .elf, preset Release, branch `embedded-mvp`", env=EMB,
              steps=["Build the course project with `cmake --preset Release`.", "Flash the .elf with J-Link (`loadfile`, `verify`).", "Open the USB-CDC shell and the RTT viewer."],
              observed="Build without errors, J-Link reports *Verify successful*, logs visible on RTT and on the USB-CDC shell.",
              analysis="Baseline for all the embedded work: every later change starts from a firmware that builds and runs on the board.",
              repro="always", summary="Done. Base project runs on the board."),
    "3": dict(sev="high", build="TSM_PicoW_Sensor.uf2, branch `embedded-mvp`", env=EMB,
              steps=["Flash the firmware and open the USB-CDC shell.", "Scan the I2C bus and read the sensor from the shell.", "Compare the values with a room thermometer."],
              observed="SHT31 found at I2C address 0x44, plausible values (about 25 °C and 44 %RH), CRC of every reading checked.",
              analysis="The SHT3x returns raw 16-bit values plus a CRC-8 per word. Conversion: T = -45 + 175 * raw / 65535, RH = 100 * raw / 65535. Readings with a wrong CRC are discarded.",
              repro="always", summary="Done. Sensor readings are reliable and validated by CRC."),
    "4": dict(sev="high", build="TSM_PicoW_Sensor.uf2, branch `embedded-mvp`", env=EMB,
              steps=["Set SSID and password from the USB-CDC shell (stored in `settings.ini` in the Pico's flash).", "Reboot the board.", "Switch the access point off and on again."],
              observed="The Pico gets an IP address after reboot and reconnects by itself when the WiFi comes back.",
              analysis="Credentials are never in the source code or in the repository: they live only in the flash of the board. The McuLib WiFi callback was never registered, fixed in T6c.",
              repro="always", summary="Done. WiFi configured without secrets in the code, automatic reconnect."),
    "5": dict(sev="high", build="`broker/mosquitto.conf`, password file generated locally (not committed)", env=PC,
              steps=["Install Mosquitto and use `broker/mosquitto.conf`.", "Create the password file with `mosquitto_passwd`.", "Subscribe with `mosquitto_sub -t 'pico/sensor/#'` without and with user/password."],
              observed="Anonymous clients are refused; with user/password the Pico readings arrive. Firewall rule limited to the local subnet.",
              analysis="Credentials of the broker are kept in `broker/broker_credentials.env` (gitignored); only `broker_credentials.env.example` is in the repository.",
              repro="always", summary="Done. Broker with authentication ready for the web backend and for Docker (T12)."),
    "6": dict(sev="high", build="TSM_PicoW_Sensor.uf2, branch `embedded-mvp`", env=EMB,
              steps=["Configure the broker host and user from the shell (stored in flash).", "Run `mosquitto_sub -t 'pico/sensor/#' -v` on the PC.", "Restart the broker while the Pico is running."],
              observed="The Pico publishes `pico/sensor/temperature` and `pico/sensor/humidity` every ~10 s, payload JSON, e.g. `{\"temperature\": 24.8}`. It reconnects after a broker restart.",
              analysis="Broker reached by host name, not by a fixed IP. McuLib did not reconnect after a refused or timed-out connection and cached the broker IP forever: both fixed in T6c.",
              repro="always", summary="Done. End-to-end data link Pico -> MQTT broker."),
    "6b": dict(sev="medium", build="`web/server.py` + `web/index.html`, branch `embedded-mvp`", env=PC,
               steps=["Start the broker and run `python web/server.py`.", "Open `http://localhost:8080`.", "Call `GET /misure` and `GET /api/history`.", "Switch the Pico off and restart the server."],
               observed="Page with Chart.js chart of temperature and humidity. `/misure` returns the last 100 readings, `/api/history` the 10-minute averages of the last 48 h. With the Pico off the page stays online and shows the last data; history is saved to `web/history.json` and reloaded at start.",
               analysis="Minimal server so the team has real data from day one. It is the starting point for T8/T9 (Person 3). Optional public link through a Cloudflare tunnel (`tools/start_dashboard.ps1`).",
               repro="always", summary="Done. Minimal backend and chart available to the whole team."),
    "6c": dict(sev="high", build="TSM_PicoW_Sensor.uf2 with McuLib fixes, branch `embedded-mvp`", env=EMB,
               steps=["Run the board for several hours publishing to the broker.", "Stop and restart the broker and the WiFi during the run.", "Block the firmware on purpose and check that the board reboots."],
               observed="Before the fixes the board froze completely after some time and MQTT did not come back. After the fixes: no freeze in long runs, reconnection works, watchdog reboots the board.",
               analysis="3 McuLib bugs fixed (WiFi callback never registered, MQTT not reconnecting after a refused/timed-out connection, broker IP cached forever) and one use-after-free. The full freeze was found with the debugger: FreeRTOS list code miscompiled at -O3, fixed with `configUSE_MINI_LIST_ITEM 0`. Hardware watchdog: reboot if the firmware hangs for 5 s or cannot publish for 180 s.",
               repro="always before the fix (after some hours), never after", summary="Done. The data link does not stop anymore."),
    "7": dict(sev="medium", build="`tools/gitlab_setup.py`, repository group-3", env=("GitLab (gitlab.switch.ch), Python 3 + requests", "-"),
              steps=["Run `python tools/gitlab_setup.py --project <group path> --dry-run`, then without `--dry-run`.", "Check issues, labels, milestones, board and branches on GitLab.", "Push the existing code on `embedded-mvp`."],
              observed="Project, labels, milestones with due dates, board lists, branches and all tickets created; code pushed on `embedded-mvp`. The script is idempotent (a second run changes nothing).",
              analysis="Token read from the OS credential store or asked at runtime, never written in files. Remaining: MR `embedded-mvp` -> `main` and tag `v0.1-mvp`.",
              repro="always", summary="Setup done; closes with the first MR and the tag."),
    "8": dict(sev="high", build="`web/` backend, branch `web-mvp`", env=PC,
              steps=["Decide: extend `web/server.py` or move to FastAPI.", "Read broker host and credentials from environment variables.", "Keep `GET /misure` with the same JSON format.", "Test with the real Pico data."],
              observed="Not started. The minimal server of T6b works and can be used as reference.",
              analysis="Keeping the JSON format of `/misure` means the frontend and the tests do not have to change. Environment variables are needed for Docker (T12).",
              repro="to verify after implementation", summary="Backend ready for the frontend, the LLM endpoint and Docker."),
    "9": dict(sev="medium", build="`web/index.html` (+ JS/CSS), branch `web-mvp`", env=PC,
              steps=["Chart of temperature and humidity with Chart.js.", "Box for the recommendation next to the chart.", "Show the status of Pico and broker."],
              observed="Not started. The minimal page of T6b already has chart and status and can be reused.",
              analysis="Depends on T8 (endpoints) and T10 (recommendation text).",
              repro="to verify after implementation", summary="Final user interface of the project."),
    "10": dict(sev="medium", build="`web/` backend, branch `web-mvp`", env=PC,
               steps=["Build a prompt from the last readings.", "Call the LLM API; key only in `.env` (listed in `.env.example` without value).", "Expose `GET /raccomandazione` and show the text on the page."],
               observed="Not started.",
               analysis="The API key must never be committed. Handle timeouts and errors of the LLM so the page still works without a recommendation.",
               repro="to verify after implementation", summary="LLM recommendation next to the chart."),
    "11": dict(sev="medium", build="`docs/` design v1, branch `docs-design`", env=DOCS,
               steps=["Draw the block diagram: SHT3x - Pico W - WiFi - MQTT - web server - browser (+ LLM).", "Write 2-3 lines of responsibility per block.", "Bring it to the formative feedback session."],
               observed="Not started.",
               analysis="Base for the final design (T11b). Use the terminology of the Software Architecture course.",
               repro="-", summary="Design v1 ready for the formative feedback."),
    "11b": dict(sev="medium", build="`docs/` final design, branch `docs-design`", env=DOCS,
                steps=["Apply the feedback of the formative session.", "C4 context + container diagram, deployment view, sequence diagram of one reading.", "Link the diagrams from the README."],
                observed="Done in the draft (design/design_specification.md); to be refined after the professor feedback on the MCP diagram (T20).",
                analysis="Must match the real implementation (MQTT topics, endpoints, Docker services).",
                repro="-", summary="Final design for the hand-in."),
    "12": dict(sev="medium", build="`web/Dockerfile`, `docker-compose.yml`, branch `tests-cicd`", env=("Docker Desktop / Docker Engine", "any"),
               steps=["Write the Dockerfile of the web app.", "docker-compose with services `web` and `mosquitto`.", "Mount the password file, do not copy it into the image.", "`docker compose up` and open the page."],
               observed="Not started.",
               analysis="Inside compose the web app reaches the broker as `mosquitto`; the Pico keeps using the host name of the PC. Configuration only through environment variables (T8).",
               repro="to verify after implementation", summary="Whole backend starts with one command."),
    "13": dict(sev="medium", build="`firmware/src/tests`, preset Test", env=DEV,
               steps=["Write ~4 Unity tests: raw value -> °C/%RH conversion, CRC, MQTT payload formatting, settings read/write.", "`cmake --preset Test && cmake --build build/Test && ctest --test-dir build/Test`."],
               observed="Not started. The course project already contains Unity/CTest and the Test preset.",
               analysis="Pure functions (conversion, CRC, payload) are easy to test and cover the most important logic of the firmware.",
               repro="to verify after implementation", summary="Embedded unit tests for the course requirement."),
    "13b": dict(sev="medium", build="Test firmware, preset Test", env=EMB,
                steps=["Run the same tests on the Pico W through J-Link from CTest.", "Read the Unity result reported by CTest."],
                observed="Not started. Depends on T13.",
                analysis="Covers the \"tests on hardware\" requirement; also used by the embedded pipeline (T16) with a self-hosted runner.",
                repro="to verify after implementation", summary="Tests executed on the real board."),
    "14": dict(sev="medium", build="`web/tests/`, branch `tests-cicd`", env=PC,
               steps=["Set up pytest.", "Write ~4 tests of the types required by the course (e.g. endpoint, parsing, error case).", "Run them in the CI test stage."],
               observed="In progress: 5 web tests pass; CI integration tracked in #41. The test types are confirmed after the lesson of 8 Dec.",
               analysis="Tests must not need the real Pico: use recorded MQTT messages or a test broker.",
               repro="to verify after implementation", summary="Web tests running in CI."),
    "15": dict(sev="high", build="`.gitlab-ci.yml` (web part)", env=CI,
               steps=["Stages build, test, deploy.", "Jobs run only on changes in `web/**` (`rules: changes`).", "Green pipeline on a clean commit."],
               observed="Not started.",
               analysis="Uses the Docker image of T12 and the tests of T14.",
               repro="to verify after implementation", summary="Automatic build/test/deploy of the web app."),
    "16": dict(sev="high", build="`.gitlab-ci.yml` (embedded part), templates `.gitlab/.gitlab-ci*.yml` of the course", env=CI,
               steps=["build: compile with preset Release in the course Docker image.", "deliver: .uf2/.elf as pipeline artifacts.", "test: run ctest.", "Jobs run only on changes in `firmware/**`."],
               observed="Not started. The course templates are available.",
               analysis="The test stage on the board needs a self-hosted runner on a laptop wired to the Pico + J-Link (T17).",
               repro="to verify after implementation", summary="Automatic build and delivery of the firmware."),
    "17": dict(sev="low", build="`.gitlab-ci.yml` embedded pipeline", env=CI,
               steps=["Follow the Software Evolution labs.", "Register a self-hosted runner on a laptop with the board.", "Run the hardware tests from the pipeline."],
               observed="Blocked: waits for the Software Evolution labs.",
               analysis="Depends on T16 and T13b.",
               repro="-", summary="Embedded pipeline aligned with the Software Evolution course."),
    "18": dict(sev="medium", build="README of every folder + `.env.example`", env=("GitLab repository", "-"),
               steps=["Describe build, flash, run and configuration for firmware, broker and web.", "List every variable in `.env.example` without values.", "A member who did not write the code follows the README from zero."],
               observed="Partial: main README with structure, live data link and deadlines exists.",
               analysis="No secret may appear in the README or in the examples.",
               repro="-", summary="Anyone can build and run the project from the README."),
    "19": dict(sev="low", build="Final release on `main`", env=("TSM board + laptop + broker + web app", "-"),
               steps=["Write the demo checklist (power on, WiFi, broker, page, recommendation).", "Run it once end-to-end before the exam.", "Return the kit by the exam date."],
               observed="Not started.",
               analysis="The demo must also work if the internet link fails: plan a local fallback (localhost page).",
               repro="-", summary="Demo tested and kit returned."),
    "20": dict(sev="medium", build="`docs/mcp/` on branch `docs-design`", env=DOCS,
               steps=["Open `docs/mcp/Corrected_Diagram_MCP.pdf` and `docs/mcp/Roles_MCP.pdf`.", "Check the flow of «Get recommendation»: frontend -> backend -> LLM -> tool call -> MCP client -> MCP server -> store -> LLM -> backend -> frontend.",
                      "Send the diagram to the prof and note her feedback here."],
               observed="Diagram and roles table done after the lesson of 27 Oct (Protocols, MCP, Agentic AI): the backend runs the tool loop, the LLM only asks for tools, the MCP server is not public. On main in `docs/mcp`; the LLM box must show the school LLM (Ollama only as offline alternative). Close after the professor feedback.",
               analysis="The prof asked every group for one diagram of the lesson. It fixes the design for T21-T25: MCP client and orchestrator live in the backend (backend-managed MCP, needed because the school LLM only has basic tool calling), never in the frontend.",
               repro="-", summary="MCP design agreed in the team and checked by the prof."),
    "21": dict(sev="high", build="new `web/mcp_server/` (Python MCP SDK, `@mcp.tool()`), branch `web-mvp`", env=("Laptop or docker-compose: FastAPI backend, MCP server, Mosquitto; school LLM (OpenAI-compatible) or Ollama offline", "Windows 11 / macOS / Linux"),
               story="As the backend, I want the readings exposed as MCP tools, so that the LLM asks for the temperature only when it needs it.",
               steps=["Write an MCP server with the tool `get_latest_readings(n: int)` (n at most 100); signature = schema, docstring = description.",
                      "The tool reads the store written by the MQTT client; the store never returns more than the last 100 readings.",
                      "List the tools with an MCP client (`tools/list`) and call the tool (`tools/call`).", "Check that the port is not published outside docker-compose."],
               observed="Not started. Today `/raccomandazione` reads the readings itself and puts them in the prompt.",
               analysis="The MCP server decides which tools exist and executes them (it controls the access); it never talks to the LLM. Spec of the prof: the backend can ask only for the last 100 readings. `/api/history` (48 h of averages) goes beyond this: the team decides whether the chart keeps it.",
               repro="to verify after implementation", summary="Readings available to the LLM only through an MCP tool."),
    "22": dict(sev="high", build="`web/app/llm.py` + new MCP client module, branch `web-mvp`", env=("Laptop or docker-compose: FastAPI backend, MCP server, Mosquitto; school LLM (OpenAI-compatible) or Ollama offline", "Windows 11 / macOS / Linux"),
               story="As a user, I want a recommendation based on the current temperature, so that I know what to wear without opening the window.",
               steps=["Set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY` for the school LLM in `.env`.", "At start, connect to the MCP server and read the tool list.",
                      "On `GET /raccomandazione`: send the system prompt + tool definitions (`tools=[...]`), without readings and without MCP URL.",
                      "When the answer contains `tool_calls`, execute each one through the MCP client and append the result as a `tool` message.",
                      "Repeat until the LLM gives the final text or the iteration limit (e.g. 5) is reached; log every step."],
               observed="Not started. `ask_llm` sends one prompt with the readings to Ollama and gets the text back (no tools).",
               analysis="The LLM decides which tool to call, the orchestrator invokes it through the MCP client, the MCP server executes it: the LLM never reaches the MCP server or the store. The school LLM is shared, slow at peak hours and sometimes answers 503: timeout + rule fallback. Ollama can stay for offline development.",
               repro="to verify after implementation", summary="Recommendation produced through the MCP tool loop in the backend."),
    "23": dict(sev="medium", build="`web/index.html`, branch `web-mvp`", env=PC,
               story="As a user, I want one button for the temperature and one for a recommendation, so that the LLM is called only when I ask.",
               steps=["Button «Get temperature»: `GET /misure`, show the last reading (baseline web app, no LLM).",
                      "Second button «Get recommendation» above the recommendation box: `GET /raccomandazione?refresh=true`, show the text.",
                      "Disable the button and show a loading text while waiting; remove the automatic refresh of the recommendation."],
               observed="Not started. The page shows the chart, a «New recommendation» button and refreshes the recommendation by itself every 5 min.",
               analysis="Requirement of the prof: the baseline web app (button -> temperature) stays; on top a user button that starts the LLM call in the backend is enough. No chat and no web push (pull only). The MCP client stays in the backend: in the browser it would expose the key and the servers.",
               repro="to verify after implementation", summary="Baseline button + «Get recommendation» button, LLM called only on click."),
    "24": dict(sev="medium", build="`docker-compose.yml` + web Dockerfile, branch `tests-cicd`", env=PC,
               steps=["Keep the MCP server as a stdio subprocess of the `web` container: no separate `mcp-server` container and no own Dockerfile.", "Publish no port for the MCP server (it has none).",
                      "Pass `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY` with `env_file: .env`; add them to `.env.example` without values.",
                      "Run `docker compose up` and click both buttons."],
               observed="Not started. Decision (9 Nov): MCP server stays a stdio subprocess of the web container. Depends on T12, T21, T22.",
               analysis="«Nothing outside the private network can reach the MCP server» (corrected diagram). The prof grades Dockerfiles and compose as seen in class (no Kubernetes).",
               repro="to verify after implementation", summary="Whole web part with MCP starts with one command."),
    "25": dict(sev="medium", build="`.gitlab-ci.yml` + `tools/test_agent.py`, branch `tests-cicd`", env=CI,
               story="As a developer, I want the pipeline to run only the tests related to my change, so that I get feedback faster.",
               steps=["Add a first pipeline job that starts the agent on every push (trigger).", "Give it the goal (instructions) and tools: changed files (`git diff --name-only`), list of test suites, run one suite.",
                      "The agent chooses and runs frontend / backend / firmware suites, reads the results and writes a final report with its reasons.",
                      "Guardrails: max turns, only these tools; on error, timeout or 503 run all tests."],
               observed="Not started. Use case proposed by the prof in the lesson of 27 Oct.",
               analysis="This is the agent of the project: trigger + goal + loop with tools + guardrails, unlike the fixed `rules: changes` of T15/T16. It does not write tests, it only chooses among the existing ones. Memory is optional (the prof's example agent had none).",
               repro="to verify after implementation", summary="CI runs only the tests that the agent considers relevant."),
    "26": dict(sev="medium", build="`web/tests/`, branch `tests-cicd`", env=PC,
               story="As a team, we want one unit, one integration and one end-to-end test on the MCP part, so that we cover the test types of the course.",
               steps=["Unit test: orchestrator with a fake LLM that first returns a tool call, then the final text; plus a test of the iteration limit.",
                      "Integration test: start the MCP server, call `tools/list` and `tools/call`, check the 100-readings limit.", "End-to-end test: open the page, click «Get recommendation», a text appears."],
               observed="Not started. Depends on T21-T23.",
               analysis="The prof wants 2-3 tests, at least one unit, one integration and one end-to-end, and that we can say which is which. No real LLM in unit tests.",
               repro="to verify after implementation", summary="The MCP part is covered by the three test types."),
    "27": dict(sev="low", build="README / `docs/`", env=DOCS,
               steps=["What problem does MCP solve here? Would the readings in the prompt or a plain `GET /api/...` be enough? Do the benefits beat tokens, latency and one more service?",
                      "Why an agent instead of an LLM call, fixed pipeline rules or a cron job? When would it be a good fit (trigger + memory)?", "Write 2-3 lines for each answer."],
               observed="Done in the draft (design/design_specification.md section 9).",
               analysis="The prof does not want a report: a short, clear assessment that we can defend at the exam. Success = correct design and implementation with MCP + agent, and knowing why it is overkill.",
               repro="-", summary="Short critical assessment of the deliberate over-engineering."),
    "28": dict(sev="medium", build="`docs/` (C4, deployment, sequence)", env=DOCS,
               steps=["Add MCP server, MCP client, orchestrator, LLM and CI agent to the C4 diagrams.", "Name the architecture styles used (client-server, publish-subscribe / observer for MQTT, ...).",
                      "Answer «What design pattern(s) does MCP implement?» after the Software Architecture lesson.", "Send the diagrams to the prof early (formative feedback)."],
               observed="Done in the draft (design/design_specification.md section 2).",
               analysis="Naming the architecture styles gives extra points. Design specs are graded only at the end of the semester, but feedback before helps.",
               repro="-", summary="Design spec with MCP, agent, styles and patterns."),
    "29": dict(sev="medium", build="all branches, GitLab board", env=("GitLab (gitlab.switch.ch)", "-"),
               steps=["Write every commit as `type(scope): text` (Conventional Commits) and name the ticket (e.g. `feat(web): MCP tool loop (T22)`).",
                      "Add a user story to every feature ticket.", "Move the tickets on the board while working."],
               observed="Commits before 27 Oct do not always follow the rules; the prof counts only from the lesson of 27 Oct.",
               analysis="GitLab board, conventional commits and user stories are a non-negligible part of the grade: «easy to lose and easy to get».",
               repro="-", summary="Process rules applied by the whole team until the hand-in."),
}


class GitLab:
    def __init__(self, url, token, dry):
        self.api = url.rstrip("/") + "/api/v4"
        self.s = requests.Session()
        self.s.headers["PRIVATE-TOKEN"] = token
        self.dry = dry

    def get(self, path, **params):
        r = self.s.get(self.api + path, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    def get_all(self, path, **params):
        out, page = [], 1
        while True:
            chunk = self.get(path, per_page=100, page=page, **params)
            out += chunk
            if len(chunk) < 100:
                return out
            page += 1

    def post(self, path, data):
        if self.dry:
            print("  [dry-run] POST", path, {k: v for k, v in data.items() if k != "description"})
            return {"id": 0, "iid": 0, "name": data.get("name", ""), "default_branch": "main"}
        r = self.s.post(self.api + path, json=data, timeout=30)
        if r.status_code >= 400:
            sys.exit(f"POST {path} -> {r.status_code}: {r.text}")
        return r.json()

    def put(self, path, data):
        if self.dry:
            print("  [dry-run] PUT", path, data)
            return {}
        r = self.s.put(self.api + path, json=data, timeout=30)
        if r.status_code >= 400:
            sys.exit(f"PUT {path} -> {r.status_code}: {r.text}")
        return r.json()


def find_project(gl, full_path):
    try:
        return gl.get("/projects/" + quote(full_path, safe=""))
    except requests.HTTPError as e:
        if e.response.status_code == 404:
            return None
        raise


def ensure_project(gl, args, me):
    ns_path = args.namespace or me["username"]
    full = f"{ns_path}/{args.name}"
    p = find_project(gl, full)
    if p:
        print("project exists:", p["web_url"])
        return p
    data = {"name": args.name, "path": args.name, "visibility": "private", "initialize_with_readme": not args.push,
            "merge_method": "merge", "remove_source_branch_after_merge": True,
            "description": "TSM Pico W IoT project: SHT3x sensor, MQTT, web app with LLM recommendations"}
    if args.namespace:
        data["namespace_id"] = gl.get("/namespaces/" + quote(args.namespace, safe=""))["id"]
    p = gl.post("/projects", data)
    print("project created:", p.get("web_url", full))
    return p


def git(repo, env, *cmd):
    r = subprocess.run(["git", "-C", repo, *cmd], env=env)
    return r.returncode == 0


def push_structure(gl, token, p, repo):
    if gl.dry:
        print("  [dry-run] push", repo, "->", p.get("http_url_to_repo", ""))
        return
    remote = p["http_url_to_repo"]
    auth = base64.b64encode(f"oauth2:{token}".encode()).decode()
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="http.extraHeader", GIT_CONFIG_VALUE_0=f"Authorization: Basic {auth}")
    if not git(repo, env, "remote", "get-url", "origin"):
        git(repo, env, "remote", "add", "origin", remote)
    if git(repo, env, "fetch", "origin", "main"):
        if not git(repo, env, "merge-base", "--is-ancestor", "FETCH_HEAD", "HEAD"):
            if not git(repo, env, "rebase", "-X", "theirs", "FETCH_HEAD"):
                sys.exit("rebase failed: resolve it in " + repo)
    if not git(repo, env, "push", "-u", "origin", "main"):
        sys.exit("push failed")
    print("structure pushed on main")


def ensure_labels(gl, pid):
    have = {l["name"]: l for l in gl.get_all(f"/projects/{pid}/labels")} if pid else {}
    for name, color in LABELS.items():
        if name not in have:
            have[name] = gl.post(f"/projects/{pid}/labels", {"name": name, "color": color})
            print("label:", name)
        elif have[name]["color"].lower() != color and have[name].get("is_project_label", True):
            gl.put(f"/projects/{pid}/labels/{have[name]['id']}", {"color": color})
            print("label color:", name)
    return have


def ensure_milestones(gl, pid):
    have = {m["title"]: m for m in gl.get_all(f"/projects/{pid}/milestones")} if pid else {}
    for title, desc in MILESTONES.items():
        if title not in have:
            have[title] = gl.post(f"/projects/{pid}/milestones", {"title": title, "description": desc})
            print("milestone:", title)
    return have


def ensure_board(gl, pid, labels):
    boards = gl.get(f"/projects/{pid}/boards") if pid else []
    board = boards[0] if boards else gl.post(f"/projects/{pid}/boards", {"name": "Development"})
    have = {l["label"]["name"] for l in board.get("lists", []) if l.get("label")}
    for name in BOARD_LISTS:
        if name not in have:
            gl.post(f"/projects/{pid}/boards/{board['id']}/lists", {"label_id": labels[name]["id"]})
            print("board list:", name)


def ensure_branches(gl, pid, ref):
    have = {b["name"] for b in gl.get_all(f"/projects/{pid}/repository/branches")} if pid else set()
    for b in BRANCHES:
        if b not in have:
            gl.post(f"/projects/{pid}/repository/branches", {"branch": b, "ref": ref})
            print("branch:", b)


def parse_people(text):
    people = {}
    for part in filter(None, (text or "").split(",")):
        k, v = part.split("=", 1)
        people[k.strip()] = v.strip()
    return people


def resolve_users(gl, people):
    ids = {}
    for person, username in people.items():
        found = gl.get("/users", username=username)
        if not found:
            sys.exit(f"user not found: {username}")
        ids[person] = found[0]["id"]
    return ids


def ensure_members(gl, pid, ids, me_id):
    have = {m["id"] for m in gl.get_all(f"/projects/{pid}/members/all")} if pid else set()
    for uid in set(ids.values()):
        if uid not in have and uid != me_id:
            gl.post(f"/projects/{pid}/members", {"user_id": uid, "access_level": 40})
            print("member added:", uid)


def assignees_for(owner, ids):
    if owner == "all":
        return list(set(ids.values()))
    return [ids[p] for p in owner.split("+") if p in ids]


def description(t):
    num, title, phase, branch, owner, label, prio, ms, status, criteria = t
    d = DETAILS[num]
    who = "everyone" if owner == "all" else " + ".join(f"Person {p}" for p in owner.split("+"))
    box = "x" if status == "done" else " "
    lines = [f"**User story:** {d['story']}", ""] if d.get("story") else []
    lines += [f"**Release / build:** {d['build']}", "", "**Environment:**", "", d["env"][0], "",
             f"**Operating System:** {d['env'][1]}", "", "**Steps to reproduce / verify**", ""]
    lines += [f"{i}. {step}" for i, step in enumerate(d["steps"], 1)]
    lines += ["", "**Expected behaviour**", ""]
    lines += [f"- [{box}] {c}" for c in criteria]
    lines += ["", "**Observed behaviour**", "", d["observed"], "", "**Analysis**", "", d["analysis"], "",
              f"**Reproducibility:** {d['repro']}.", "", "**Summary:**", "", d["summary"], "",
              "**Definition of Done**", "",
              "- [ ] code on the milestone branch, MR reviewed by someone who did not commit on it",
              "- [ ] pipeline green (once CI exists)", "- [ ] README / docs updated", "",
              f"Phase {phase} · branch `{branch}` · owner {who} · priority {prio} · severity {d['sev']}"]
    return "\n".join(lines)


def issue_labels(t, done_state):
    num, title, phase, branch, owner, label, prio, ms, status, criteria = t
    labels = [label, f"priority::{prio}", f"severity::{DETAILS[num]['sev']}"]
    state = done_state if status == "done" else status
    if state in ("In Progress", "In Review", "blocked"):
        labels.append(state)
    return labels


def ensure_issues(gl, pid, milestones, ids, done_state, tickets):
    have = {i["title"].split(" ", 1)[0]: i for i in gl.get_all(f"/projects/{pid}/issues", scope="all")} if pid else {}
    for t in tickets:
        num, title, phase, branch, owner, label, prio, ms, status, criteria = t
        key = f"T{num}"
        if key in have:
            continue
        data = {"title": f"{key} {title}", "description": description(t), "labels": ",".join(issue_labels(t, done_state)),
                "milestone_id": milestones[ms]["id"], "assignee_ids": assignees_for(owner, ids)}
        issue = gl.post(f"/projects/{pid}/issues", data)
        print(f"issue #{issue['iid']}: {key} {title}")


def update_issues(gl, pid, ids, done_state, tickets):
    have = {i["title"].split(" ", 1)[0]: i for i in gl.get_all(f"/projects/{pid}/issues", scope="all")} if pid else {}
    for t in tickets:
        i = have.get(f"T{t[0]}")
        if not i:
            continue
        data = {}
        if i["description"] != description(t):
            data["description"] = description(t)
        want = issue_labels(t, done_state)
        keep = [l for l in i["labels"] if l in ("In Progress", "In Review", "blocked")]
        labels = [l for l in want if l not in ("In Progress", "In Review", "blocked")] + keep
        if sorted(labels) != sorted(i["labels"]):
            data["labels"] = ",".join(labels)
        assignees = assignees_for(t[4], ids)
        if assignees and t[4] != "all" and not i["assignees"]:
            data["assignee_ids"] = assignees
        if data:
            gl.put(f"/projects/{pid}/issues/{i['iid']}", data)
            print(f"issue updated: T{t[0]}", sorted(k for k in data))


def ensure_due_dates(gl, pid, milestones, only):
    for title, due in MILESTONE_DUE.items():
        m = milestones[title]
        if m.get("due_date") != due:
            gl.put(f"/projects/{pid}/milestones/{m['id']}", {"due_date": due})
            print("milestone due:", title, due)
    issues = gl.get_all(f"/projects/{pid}/issues", scope="all") if pid else []
    for i in issues:
        num = i["title"].split(" ", 1)[0][1:]
        due = DUE.get(num) if not only or num in only else None
        if due and i.get("due_date") != due:
            gl.put(f"/projects/{pid}/issues/{i['iid']}", {"due_date": due})
            print(f"issue due: T{num} {due}")


def stored_token(url):
    host = url.split("://", 1)[-1].strip("/")
    r = subprocess.run(["git", "credential", "fill"], input=f"protocol=https\nhost={host}\nusername=oauth2\n\n",
                       capture_output=True, text=True, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    for line in r.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="https://gitlab.switch.ch")
    ap.add_argument("--name", default="tsm-picow-iot")
    ap.add_argument("--namespace", help="group path; default = personal namespace")
    ap.add_argument("--project", help="existing project path, e.g. group/name (sets --namespace and --name)")
    ap.add_argument("--push", help="local repository to push on main before creating branches")
    ap.add_argument("--list", action="store_true", help="list your projects and exit")
    ap.add_argument("--people", help="1=user,2=user,3=user,4=user (GitLab usernames)")
    ap.add_argument("--me", help="your person number (1-4): your tickets are assigned to you")
    ap.add_argument("--done-state", default="In Progress", choices=["In Progress", "In Review"])
    ap.add_argument("--only", help="ticket numbers to create/update, e.g. 20,21 (other issues are not touched)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token = os.environ.get("GITLAB_TOKEN") or stored_token(args.url) or getpass.getpass("GitLab personal access token (scope api): ")
    gl = GitLab(args.url, token, args.dry_run)
    me = gl.get("/user")
    print("logged in as", me["username"])

    if args.list:
        for pr in gl.get_all("/projects", membership="true", simple="true", order_by="last_activity_at"):
            print(" ", pr["path_with_namespace"])
        return
    if args.project:
        args.namespace, args.name = args.project.strip("/").rsplit("/", 1)

    people = parse_people(args.people)
    ids = resolve_users(gl, people)
    if args.me:
        ids[args.me] = me["id"]

    p = ensure_project(gl, args, me)
    pid = p["id"]
    if args.push:
        push_structure(gl, token, p, args.push)
        if pid:
            p = gl.get(f"/projects/{pid}")
    labels = ensure_labels(gl, pid)
    milestones = ensure_milestones(gl, pid)
    ensure_board(gl, pid, labels)
    ensure_branches(gl, pid, p.get("default_branch") or "main")
    ensure_members(gl, pid, ids, me["id"])
    only = set(args.only.split(",")) if args.only else set()
    tickets = [t for t in TICKETS if not only or t[0] in only]
    ensure_issues(gl, pid, milestones, ids, args.done_state, tickets)
    update_issues(gl, pid, ids, args.done_state, tickets)
    ensure_due_dates(gl, pid, milestones, only)
    print("done:", p.get("web_url", ""))


if __name__ == "__main__":
    main()
