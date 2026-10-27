# TSM Pico W IoT

Raspberry Pi Pico W with an SHT3x sensor publishes temperature and humidity over MQTT; a web app shows the last readings with a chart and LLM-based recommendations.

```
SHT3x -> Pico W -> WiFi -> MQTT broker (Mosquitto) -> web server -> browser (+ LLM)
```

## Live data

Dashboard with the real readings from the Pico W: *(not published in this public mirror)*

- `/` chart of temperature and humidity (10-min averages, last 48 h)
- `/misure` last 100 readings as JSON
- `/api/history` 10-min averages as JSON

The link is a Cloudflare quick tunnel from Person 1's laptop: it works only while that laptop is on, and it changes when the tunnel restarts. The link is not published in this public mirror.

## Deadlines

Goal: **whole project ready on 1 December 2026**. Dates are also set on the GitLab milestones and issues.

| Milestone | Due | Content |
|---|---|---|
| `v0.1-mvp` | **2 Oct 2026** | embedded MVP reviewed and merged (sensor + WiFi + MQTT + minimal data link) |
| `v0.2-web` | **6 Nov 2026** | web app with chart + LLM recommendation on real data |
| `v1.0-submission` | **1 Dec 2026** | design, tests, Docker and CI/CD green on `main` |

| Person | Ticket | Due |
|---|---|---|
| Everyone | T1 toolchain on own laptop | 2 Oct |
| Everyone | T18 README of own part + `.env.example` | 27 Nov |
| 1 | T2, T3, T4, T6, T6b, T6c review + merge of `embedded-mvp` | 2 Oct |
| 2 | T11 design v1 (block diagram + responsibilities) | 16 Oct |
| 2 | T13 embedded unit tests (Unity/CTest) | 23 Oct |
| 2 | T13b embedded tests on the board | 6 Nov |
| 2 | T11b final design (C4, deployment, sequence) | 20 Nov |
| 2 | T19 demo checklist + kit return | 27 Nov |
| 3 | T5 broker (done) review | 2 Oct |
| 3 | T8 backend + `GET /misure` (env variables for broker) | 16 Oct |
| 3 | T10 `GET /raccomandazione` with LLM | 30 Oct |
| 3 | T9 final frontend (chart + recommendation) | 6 Nov |
| 4 | T16 embedded pipeline (build/deliver, then test) | 16 Oct |
| 4 | T12 Dockerfile + docker-compose | 30 Oct |
| 4 | T15 web pipeline (build/test/deploy) | 13 Nov |
| 3 + 4 | T14 web tests (pytest) | 20 Nov |
| 4 | T17 align embedded pipeline to Software Evolution | 27 Nov |
| 1 | T20 MCP design: corrected diagram + roles, sent to the prof | 30 Oct |
| 3 | T21 MCP server: typed tools on the last 100 readings (not public) | 6 Nov |
| 3 | T22 MCP client + orchestrator (tool loop) with the school LLM | 6 Nov |
| 3 | T23 «Get temperature» baseline + second button «Get recommendation» | 6 Nov |
| 4 | T24 docker-compose: MCP server service + school LLM config | 13 Nov |
| 4 | T25 CI agent: choose the tests to run after each commit | 20 Nov |
| 3 + 4 | T26 tests for MCP and the tool loop (unit, integration, end-to-end) | 20 Nov |
| 2 | T28 design spec: architecture styles + design pattern of MCP | 20 Nov |
| 2 | T27 critical assessment: why MCP + agent are overkill here | 27 Nov |
| Everyone | T29 conventional commits + user stories on the board (from 27 Oct) | 1 Dec |

27 Nov – 1 Dec: buffer for fixes, final check of the demo, tag `v1.0-submission`.

## Structure

| Folder | Content | Owner |
|---|---|---|
| `firmware/` | course project TSM_PicoW_Sensor with our fixes (runs on the board) | Person 1 |
| `firmware/src/tests/` | Unity/CTest tests, also run on the board | Person 2 |
| `firmware-min/` | our minimal firmware (SHT3x, WiFi, MQTT) | Person 1 |
| `web/` | backend, frontend, LLM recommendation | Person 3 |
| `web/tests/` | pytest | Person 4 |
| `broker/` | Mosquitto configuration | Person 3 |
| `tools/` | Pico shell, flash and GitLab setup scripts | Person 1 |
| `docs/` | design, master plan | Person 2 |
| `docker-compose.yml`, `.gitlab-ci.yml` | Docker and CI/CD | Person 4 |

Branches: `embedded-mvp`, `web-mvp`, `docs-design`, `tests-cicd`, merged into `main` through merge requests (merge commit, no squash).

Secrets never go into the repository: copy `.env.example` to `.env` and `broker/broker_credentials.env.example` to `broker/broker_credentials.env`, then fill in the values locally.
