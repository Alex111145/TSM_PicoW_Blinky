# Demo checklist (T19)

Checklist for the final demo of the project. Run it once end-to-end before the demo day and tick the boxes in issue #23.

## The day before

- [ ] `main` is up to date, last pipeline on `main` is green
- [ ] Firmware: the latest `TSM_PicoW_Sensor.uf2` from the release (or from the `build` job artifacts) is flashed on the Pico W
- [ ] Pico W + SHT31 (I2C0, GP16 SDA, GP17 SCL) + J-Link + 2 USB cables in the bag
- [ ] WiFi credentials of the demo network stored on the Pico (USB-CDC shell), never in the code
- [ ] `.env` with `LLM_API_KEY` (school LLM) and `broker/broker_credentials.env` on the demo laptop, not in git
- [ ] Ollama with `qwen3.5:9b` pulled on the laptop, in case the school LLM is down
- [ ] Laptop charged, charger in the bag

## Start (about 5 minutes)

1. Start the broker (`docker compose up` once T12/T24 are done; until then Mosquitto as in `broker/README.md`).
2. Start the web app (`docker compose up` or `python web/server.py`), open `http://localhost:8080`.
3. Plug in the Pico W: within ~10 s new readings arrive (`mosquitto_sub -t "pico/sensor/#" -v` to check).

## What we show

- [ ] **Get temperature**: the last reading, no LLM involved (baseline)
- [ ] Chart with the history
- [ ] **Get recommendation**: answer of the school LLM through the MCP tool loop; the page shows which tools were used
- [ ] Fallback: stop the LLM (wrong key or no network) → the page still shows a rule-based recommendation (`"source": "rules"`)
- [ ] Tests: `python -m pytest web/tests -v` (unit, integration, end-to-end) and the on-target tests (`ctest --test-dir build/Test` in `firmware/`, or the `test-on-target` job)
- [ ] Pipelines on GitLab: firmware build + release, web tests, on-target tests
- [ ] GitLab board: user stories, iterations (milestones), stages, closed issues linked to commits
- [ ] Design in `design/` (C4 level 1 + 2, deployment, sequence diagram)

## If something fails

| Problem | Plan B |
|---|---|
| No internet / school LLM down | rules answer, or Ollama offline (`LLM_BASE_URL=http://localhost:11434/v1`) |
| Demo WiFi blocks the Pico | phone hotspot, store its credentials on the Pico beforehand |
| Pico does not publish | flash the release `.uf2` again, check the RTT log with the J-Link |
| Docker does not start | run broker and web app without Docker (`broker/README.md`, `web/README.md`) |

## After the exam

- [ ] Kit (Pico W, SHT31, J-Link, cables) returned to Prof. Styger at the exam date at the latest (kit list on Moodle: "List of Hardware Kits")
