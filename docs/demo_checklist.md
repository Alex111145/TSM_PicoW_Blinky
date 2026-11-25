# Demo checklist (T19)

Checklist for the final demo of the project. Run it once end-to-end before the demo day (dry run, issue #23) and tick the boxes in the issue.

## The day before

- [ ] `main` is up to date, last pipeline on `main` is green
- [ ] Firmware: the latest `TSM_PicoW_Sensor.uf2` from the release (or from the `build` job artifacts) is flashed on the Pico W
- [ ] Pico W + SHT31 (I2C0, GP16 SDA, GP17 SCL) + J-Link + 2 USB cables in the bag
- [ ] WiFi credentials of the demo network stored on the Pico (USB-CDC shell), never in the code
- [ ] `.env` (copied from `.env.example`, with MQTT user/password and `LLM_API_KEY` for the school LLM) on the demo laptop, not in git
- [ ] Docker Desktop running, images built once (`docker compose build`), so the demo does not wait for downloads
- [ ] Ollama with `qwen3.5:9b` pulled on the laptop, in case the school LLM is down
- [ ] Laptop charged, charger in the bag

## Start (about 5 minutes)

1. `docker compose up --build` in the repository root: starts the two services `mosquitto` (broker with authentication) and `web`; wait until both are healthy (`docker compose ps`).
2. Open `http://localhost:8080`.
3. Plug in the Pico W: within ~10 s new readings arrive (check with `docker compose logs -f web`, or `mosquitto_sub -t "pico/sensor/#" -v` with the broker credentials).

## What we show

- [ ] **Get temperature**: the last reading, no LLM involved (baseline)
- [ ] Chart with the last 100 readings
- [ ] **Get recommendation**: answer of the school LLM through the MCP tool loop; the page shows which tools were used
- [ ] Fallback: stop the LLM (wrong key or no network) → the page still shows a rule-based recommendation (`"source": "rules"`)
- [ ] Web tests (overview in `web/web-tests.md`):
  - [ ] `python -m pytest web/tests -v` (unit tests with test doubles, integration test)
  - [ ] `cd web/frontend-tests && npm ci && npm test` (Cypress unit tests of the page with stubs and spies)
- [ ] Embedded tests in `firmware/`:
  - [ ] host unit tests: `cmake --preset HostTest`, `cmake --build --preset host-test`, `ctest --test-dir build/HostTest`
  - [ ] on-target tests on the Pico W with the J-Link: `cmake --preset Test`, `cmake --build --preset app-test`, `ctest --test-dir build/Test` (or the `test-on-target` job)
- [ ] Pipelines on GitLab: firmware `build`, `firmware-host-test`, `test-on-target`; web image built with Docker-in-Docker and pushed to the Container Registry, `web-service-test`, `web-test`, `web-frontend-test`, `compose-test`; `smart-test-agent`; release on tag `v1.0.0` (Release, `.uf2` package, Pages, `web:v1.0.0`)
- [ ] GitLab board: user stories, story points (`sp::N`), milestones, merge requests with review, closed issues linked to commits
- [ ] Design in `design/` (C4 levels 1–3, deployment with the Docker services, code structure, LLM use cases) and `ci-strategy.md`

## If something fails

| Problem | Plan B |
|---|---|
| No internet / school LLM down | rules answer, or Ollama offline (`LLM_BASE_URL=http://localhost:11434/v1`) |
| Demo WiFi blocks the Pico | phone hotspot, store its credentials on the Pico beforehand |
| Pico does not publish | flash the release `.uf2` again, check the RTT log with the J-Link |
| Docker does not start | run broker and web app without Docker (`broker/README.md`, `web/README.md`) |
| `test-on-target` hangs on the J-Link | unplug and plug the J-Link again; USB selective suspend must be off on the laptop |

## After the exam

- [ ] Kit (Pico W, SHT31, J-Link, cables) returned to Prof. Styger at the exam date at the latest (kit list on Moodle: "List of Hardware Kits")
