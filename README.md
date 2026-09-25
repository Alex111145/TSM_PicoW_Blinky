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
| `docs/` | design, technical guide, master plan | Person 2 |
| `docker-compose.yml`, `.gitlab-ci.yml` | Docker and CI/CD | Person 4 |

Branches: `embedded-mvp`, `web-mvp`, `docs-design`, `tests-cicd`, merged into `main` through merge requests (merge commit, no squash).

Secrets never go into the repository: copy `.env.example` to `.env` and `broker/broker_credentials.env.example` to `broker/broker_credentials.env`, then fill in the values locally.
