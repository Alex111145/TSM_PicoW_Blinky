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

The link is a Cloudflare quick tunnel from Alessio's laptop: it works only while that laptop is on, and it changes when the tunnel restarts. The link is not published in this public mirror.

## Deadlines

**Our final submission: 5 December 2026**, with an email to both professors. Everything is on `main` by **2 December 2026**; final check and tag on 3–4 December. (Official deadline, early option: 16 December 2026, 23:59; we hand in earlier.) Dates are also set on the GitLab milestones and issues.

| Milestone | Due | Content |
|---|---|---|
| `v0.1-mvp` | 2 Oct 2026 (done) | embedded MVP (sensor + WiFi + MQTT + minimal data link) |
| `v0.2-web` | 6 Nov 2026 (done) | web app with chart + LLM recommendation over MCP on real data |
| `v0.3-design` | **23 Nov 2026** | LLM use cases, design specification draft + feedback of the professor, poker planning |
| `v1.0-submission` | **5 Dec 2026** | Docker Compose, web and embedded tests, CI/CD web and embedded, CI agent, final design, tag `v1.0.0` |

| Who | What | Due |
|---|---|---|
| Person 3, Person 2 | poker scores for #40 and #41 (privately to Alessio) | 13 Nov |
| Person 2 | review of the design, sections 2, 3, 4, 7, 8 (#37); review + merge MR !11 | 16 Nov |
| Person 3 | review of the design, sections 5, 6 + LLM-use-cases.md (#38) | 16 Nov |
| Person 3 | `poker_planning_retro.md` (#39) | 20 Nov |
| Alessio | design corrections + request for feedback to the professor | 20 Nov |
| Person 3 | Docker Compose (#40, with #15 and #31) | 30 Nov |
| Person 2 | web tests in the CI pipeline, including the e2e test (#41, #19) | 30 Nov |
| Alessio | broker in Docker + test with the board (#40 tasks 3, 5); tests on the board (#17, #21, #23) | 30 Nov |
| Person 2 | CI agent (#42, #32) and README (#22) | 2 Dec |
| Alessio | final version of the design | 2 Dec |
| Person 3 | web tests: test types and test doubles of the course (#18; the lesson of 8 Dec comes after our submission, use the slides) | 2 Dec |
| Everyone | conventional commits with `Refs #NN`, board up to date (#36) | 5 Dec |
| Alessio | final check and tag `v1.0.0` (3–4 Dec), email to the professors (5 Dec) | 3–5 Dec |

## Structure

| Folder | Content | Owner |
|---|---|---|
| `firmware/` | course project TSM_PicoW_Sensor with our fixes (runs on the board) | Alessio |
| `firmware/src/tests/` | Unity/CTest tests, also run on the board | Person 2 |
| `firmware-min/` | our minimal firmware (SHT3x, WiFi, MQTT) | Alessio |
| `web/` | backend, frontend, MCP server, LLM recommendation | Person 3 |
| `web/tests/` | pytest (unit, integration, end-to-end with Playwright) | Person 3 |
| `broker/` | Mosquitto configuration | Person 3 (T5), Alessio (Docker part, #40) |
| `design/` | design specification and LLM use cases | everyone |
| `docs/` | MCP diagram (`docs/mcp/`), design v1, master plan | Alessio, Person 2 |
| `tools/` | Pico shell, flash and GitLab setup scripts | Alessio |
| `cicd/`, `.gitlab-ci.yml` | firmware CI/CD (Person 4, until 9 Nov), on-target tests (Alessio), web jobs and CI agent (Person 2) | Person 2 |
| `docker-compose.yml`, `web/Dockerfile` | Docker Compose (#40), tested with the real board on 16 Nov 2026 | Person 3 |

Branches are merged into `main` through merge requests (merge commit, no squash).
The branching and commit rules (trunk-based development, Conventional Commits, review, board) are in [`ci-strategy.md`](ci-strategy.md).

Secrets never go into the repository: copy `.env.example` to `.env` and `broker/broker_credentials.env.example` to `broker/broker_credentials.env`, then fill in the values locally.
