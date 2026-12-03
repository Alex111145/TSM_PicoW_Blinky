# TSM Pico W IoT

> **Public mirror.** Copy of the Group 3 project of the TSM Software Engineering course (originally hosted on the school GitLab), with all branches and tags. The personal data of the other team members (names and e-mail addresses in files, PDFs and commit metadata) has been replaced in the whole history by their role in the team: Person 2, Person 3, Person 4.

Raspberry Pi Pico W with an SHT3x sensor publishes temperature and humidity over MQTT; a web app shows the last readings with a chart and LLM-based recommendations.

```
SHT3x -> Pico W -> WiFi -> MQTT broker (Mosquitto) -> web server -> browser (+ LLM)
```

**Graders:** every deliverable of the group project (board, design, Docker, web tests, embedded tests, CI/CD) is listed with links in [`DELIVERABLES.md`](DELIVERABLES.md).

## Live data

Dashboard with the real readings from the Pico W: *(not published in this public mirror)*

- `/` chart of temperature and humidity (10-min averages, last 48 h)
- `/misure` last 100 readings as JSON
- `/api/history` 10-min averages as JSON

The link is a Cloudflare quick tunnel from Alessio's laptop: it works only while that laptop is on, and it changes when the tunnel restarts. The link is not published in this public mirror.

## Run the web app and broker

The quickest way to run the dashboard and MQTT broker locally is Docker Compose. Install Docker with the Compose v2 plugin, then from the repository root:

```sh
cp .env.example .env
```

Edit `.env` and set `MQTT_USER` and `MQTT_PASS` to non-empty values. Set `LLM_API_KEY` if you want recommendations from the school LLM; leave it empty to run without that service (the app can return a rule-based recommendation). Do not commit `.env`.

Build and start both services:

```sh
docker compose up --build
```

Open the dashboard at <http://localhost:8080>. The broker listens on port `1883`; configure the Pico with the IP address of this computer on the same network, not `localhost`. The broker user and password on the Pico must match `MQTT_USER` and `MQTT_PASS` in `.env`.

Use `docker compose logs -f` to follow the service logs and `docker compose down` to stop the stack. Readings are stored in the `web-data` Docker volume and survive a restart; `docker compose down -v` also deletes that data.

## Environment variables

`.env.example` lists the complete set of variables used by the Compose stack. Its values are intentionally blank; copy it to `.env` and enter local settings there. Defaults below are supplied by the application when a value is left empty.

| Variable | Required | Default / purpose |
|---|---|---|
| `MQTT_HOST` | No | `localhost` for a locally run web server. Docker Compose overrides it with `mosquitto`. |
| `MQTT_PORT` | No | `1883`, the broker port. |
| `MQTT_USER` | Yes for Docker Compose | MQTT username. Compose creates the broker account from this value. |
| `MQTT_PASS` | Yes for Docker Compose | MQTT password. Use the same credentials on the Pico. |
| `LLM_BASE_URL` | No | `https://litellm.kube-ext.isc.heia-fr.ch/v1`, the school LLM endpoint. Override for an OpenAI-compatible local service such as Ollama. |
| `LLM_MODEL` | No | `qwen3.8:27b` for the school LLM; choose a tool-calling model when overriding the endpoint. |
| `LLM_API_KEY` | Only if required by the selected LLM | API key for the school LLM. Keep it out of source control; Ollama can run without a key. |
| `LLM_TIMEOUT` | No | `60` seconds per LLM request. |

The Compose setup requires non-empty MQTT credentials and reports an error if either is missing. For the other variables, an empty value uses the application default.

## Firmware: build, flash, run and configure

The primary board firmware is in `firmware/`. It targets a Raspberry Pi Pico W and the SHT31 sensor (I2C0, GP16 SDA and GP17 SCL). Install CMake 3.28 or newer, Ninja, the GNU Arm embedded toolchain, and the Raspberry Pi Pico SDK. Set `PICO_SDK_PATH` to the SDK directory before building:

```sh
# macOS/Linux
export PICO_SDK_PATH=/path/to/pico-sdk

cd firmware
cmake --preset Release
cmake --build --preset app-release
```

In PowerShell, set the SDK path for the current terminal with `$env:PICO_SDK_PATH = "C:\path\to\pico-sdk"` before running the CMake commands. The UF2 image is `firmware/build/Release/TSM_PicoW_Sensor.uf2`.

To flash over USB, disconnect the Pico W, hold **BOOTSEL** while reconnecting it, and wait for the `RPI-RP2` drive to appear. Copy the UF2 image to that drive; the board reboots and starts the firmware:

```sh
# Replace the destination with the mounted RPI-RP2 drive on your computer.
cp build/Release/TSM_PicoW_Sensor.uf2 /Volumes/RPI-RP2/
```

For Windows, use `Copy-Item build\Release\TSM_PicoW_Sensor.uf2 E:\` with the actual drive letter. Run these commands from `firmware/`, or adjust the image path if running them elsewhere.

Configure the running board through its USB CDC serial shell (115200 baud, 8 data bits, no parity, 1 stop bit) or SEGGER RTT. Use a serial terminal for your operating system and enter:

```text
wifi set ssid "your-wifi-name"
wifi set pwd "your-wifi-password"
wifi disable
wifi enable
mqttclient set broker "192.168.1.10"
mqttclient set user "your-mqtt-user"
mqttclient set pass "your-mqtt-password"
mqttclient connect
wifi status
mqttclient status
```

Replace the example Wi-Fi details, broker IP and MQTT credentials with your own. The broker IP is the LAN address of the computer running Docker; credentials must match `.env`. Wi-Fi and MQTT settings are saved in the Pico's flash. Keep credentials private and do not include them in logs or source files. For more shell commands, see [`firmware/WiFi and MQTT.md`](firmware/WiFi%20and%20MQTT.md).

`firmware-min/` is a separate minimal firmware variant. It uses compile-time settings: copy `firmware-min/src/credentials.h.example` to `firmware-min/src/credentials.h` and set local Wi-Fi and MQTT values before building. Do not commit the resulting credentials file.

```sh
cmake -S firmware-min -B firmware-min/build -G Ninja
cmake --build firmware-min/build
```

Its UF2 image is `firmware-min/build/tsm_picow.uf2`; flash it to the Pico using BOOTSEL as described above. Unlike `firmware/`, this minimal variant reads its Wi-Fi and MQTT settings from `credentials.h` at build time and has no runtime shell configuration.

## Run the broker separately

The Mosquitto broker is configured in `broker/` and normally runs as part of the Compose stack above. To start only the broker, create `.env` as described above and run:

```sh
docker compose up -d mosquitto
docker compose logs -f mosquitto
```

The broker rejects anonymous clients. If `mosquitto-clients` is installed, check it from another terminal (replace the placeholders with the values from `.env`):

```sh
mosquitto_sub -h localhost -p 1883 -u 'your-mqtt-user' -P 'your-mqtt-password' -t 'pico/sensor/#' -v
```

See [`broker/README.md`](broker/README.md) for the broker configuration and Windows instructions, and [`web/README.md`](web/README.md) for local web development and application details.

## Testing Guide

### Firmware host tests

These native tests run on the development computer; they do not need a Pico, J-Link, or Pico SDK. From the repository root:

```sh
cd firmware
cmake --preset HostTest
cmake --build build/HostTest
ctest --test-dir build/HostTest --output-on-failure
```

### Firmware on-target tests

These tests run on a connected Pico W and require the Pico SDK and Arm toolchain, CMake, Ninja, SEGGER J-Link software with J-Run on `PATH`, and an SHT31 sensor connected to I2C0 (GP16 SDA, GP17 SCL). Set `PICO_SDK_PATH`, connect the Pico and J-Link over USB, then run from `firmware/`:

```sh
cmake --preset Test
cmake --build --preset app-test
ctest --test-dir build/Test --output-on-failure --verbose
```

The `Led`, `Sensor`, `DNS`, `Mqtt` (MQTT payload built on the target) and `Sht31` (raw conversion, CRC and status register of the SHT31 driver) Unity groups run on the board through J-Run/RTT. To run them locally inside the devcontainer Docker image, with log and JUnit report saved to `firmware/test-results/<date>-docker/`, use [`firmware/scripts/run-target-tests-docker.sh`](firmware/scripts/run-target-tests-docker.sh) (or the `.ps1` version on Windows). For a remote J-Link, set `PICO_SEGGER_IP` to the J-Link Remote Server address before configuring. See [`firmware/src/tests/README.md`](firmware/src/tests/README.md) for details.

### Web tests

The web tests need no broker, no LLM and no key: the LLM, the MCP tools and the broker are replaced by test doubles. Backend tests (pytest, Python 3.12), from the repository root:

```sh
pip install -r web/requirements-test.txt
python -m playwright install chromium   # once, for the browser test
python -m pytest web/tests -v
```

Frontend unit tests of the dashboard page (Cypress, Node 20 or newer):

```sh
cd web/frontend-tests
npm ci
npm test
```

`npm test` serves `web/` on `127.0.0.1:8081` and runs Cypress headless. In a VS Code terminal, unset `ELECTRON_RUN_AS_NODE` first, otherwise Cypress fails with "bad option: --smoke-test". Purpose, type and test double of every web test: [`web/web-tests.md`](web/web-tests.md).

## CI/CD & Releases

GitLab CI runs on branch pushes, tags, and manual pipeline starts. The `smart-test-agent` selects relevant test suites on branch pushes. The web tests (`web-test`, `web-frontend-test`) run on every commit as a fixed gate; the firmware jobs and the web image and compose jobs run only when their files change. See the [CI/CD guide](cicd/README.md) for job rules and runner requirements.

To publish a release, update `CHANGELOG.md`, merge the changes to `main`, then create and push a semantic version tag:

```sh
git tag vX.Y.Z
git push origin vX.Y.Z
```

A tag matching `vX.Y.Z` triggers the release jobs: the firmware UF2 is uploaded to the GitLab Package Registry and attached to a GitLab Release, the Doxygen documentation is published to GitLab Pages, and the tested web image is published with the matching version tag in the Container Registry.

## Documentation Links

- [Deliverables of the group project](DELIVERABLES.md)
- [Design specification](design/design_specification.md) and [design documents](design/)
- [CI/CD pipeline and release guide](cicd/README.md)
- [Web testing guide](web/web-tests.md)
- [Branching and commit strategy](ci-strategy.md)
- [Firmware build and test details](firmware/README.md)
- [Broker setup](broker/README.md)
- [Web application setup](web/README.md)

## Plan and deadlines (done)

**Final submission (early option, official deadline 16 December 2026, 23:59): release `v1.0.2` on `main`**, with an email to both professors. Tags `v1.0.0` and `v1.0.1` (1 Dec) and `v1.0.2` (2 Dec) are the final check against the grading grid. The plan below is kept as it was used; the dates are also on the GitLab milestones and issues.

| Milestone | Due | Content |
|---|---|---|
| `v0.1-mvp` | 2 Oct 2026 (done) | embedded MVP (sensor + WiFi + MQTT + minimal data link) |
| `v0.2-web` | 6 Nov 2026 (done) | web app with chart + LLM recommendation over MCP on real data |
| `v0.3-design` | 23 Nov 2026 (done) | LLM use cases, design specification draft + feedback of the professor, poker planning |
| `v1.0-submission` | 5 Dec 2026 (done 2 Dec) | Docker Compose, web and embedded tests, CI/CD web and embedded, CI agent, final design, tags `v1.0.0`–`v1.0.2` |

| Who | What | Due |
|---|---|---|
| Person 3, Person 2 | poker scores for #40 and #41 (privately to Alessio) | 13 Nov |
| Person 2 | review of the design, sections 2, 3, 4, 7, 8 (#37); review + merge MR !11 | 16 Nov |
| Person 3 | review of the design, sections 5, 6 + LLM-use-cases.md (#38) | 16 Nov |
| Person 3 | `poker_planning_retro.md` (#39) | 20 Nov |
| Alessio | design corrections + request for feedback to the professor | 20 Nov |
| Person 3 | Docker Compose (#40, with #15 and #31) | 30 Nov |
| Person 2 | web tests in the CI pipeline, including the browser integration test (#41, #19) | 30 Nov |
| Alessio | broker in Docker + test with the board (#40 tasks 3, 5); tests on the board (#17, #21, #23) | 30 Nov |
| Person 2 | CI agent (#42, #32) and README (#22) | 2 Dec |
| Alessio | final version of the design | 2 Dec |
| Person 3 | web tests: test types and test doubles of the course (#18; the lesson of 8 Dec comes after our submission, use the slides) | 2 Dec |
| Everyone | conventional commits with `Refs #NN`, board up to date (#36) | 5 Dec |
| Alessio | final check and tags `v1.0.0`, `v1.0.1` (1 Dec) and `v1.0.2` (2 Dec), email to the professors | 1–5 Dec |

## Structure

| Folder | Content | Owner |
|---|---|---|
| `firmware/` | course project TSM_PicoW_Sensor with our fixes (runs on the board) | Alessio |
| `firmware/src/tests/` | Unity/CTest tests, also run on the board | Person 2 |
| `firmware-min/` | our first minimal firmware (SHT3x, WiFi, MQTT), not deployed; its conversion, CRC and payload code is what the host tests check | Alessio |
| `web/` | backend, frontend, MCP server, LLM recommendation | Person 3 |
| `web/tests/` | pytest (unit and integration, one test in headless Chromium with Playwright) | Person 3 |
| `web/frontend-tests/` | Cypress unit tests of the dashboard page | Person 3 |
| `broker/` | Mosquitto configuration | Person 3 (T5), Alessio (Docker part, #40) |
| `design/` | design specification and LLM use cases | everyone |
| `docs/` | MCP diagram (`docs/mcp/`), design v1, master plan | Alessio, Person 2 |
| `tools/` | Pico shell, flash and GitLab setup scripts | Alessio |
| `cicd/`, `.gitlab-ci.yml` | firmware CI/CD (Person 4, until 9 Nov), on-target tests (Alessio), web jobs and CI agent (Person 2) | Person 2 |
| `docker-compose.yml`, `web/Dockerfile` | Docker Compose (#40), tested with the real board on 16 Nov 2026 | Person 3 |

Branches are merged into `main` through merge requests (merge commit, no squash).
The branching and commit rules (trunk-based development, Conventional Commits, review, board) are in [`ci-strategy.md`](ci-strategy.md).

Secrets never go into the repository: copy `.env.example` to `.env` and `broker/broker_credentials.env.example` to `broker/broker_credentials.env`, then fill in the values locally.
