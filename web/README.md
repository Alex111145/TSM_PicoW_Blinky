# web

FastAPI server that subscribes to `pico/sensor/#` and exposes `GET /misure` (last 100 readings), `GET /api/history` (10-min averages, 48 h) and the dashboard page. Next: `GET /raccomandazione` with the LLM. Tickets T8, T9, T10.

## Run

```
pip install -r web/requirements.txt
python web/server.py            # or: cd web && uvicorn app.main:app --port 8080
```

Open http://localhost:8080 (API docs: http://localhost:8080/docs).

## Configuration

Environment variables (see `.env.example`). Without them, the values are read from `.env` in the repo root, then from `broker/broker_credentials.env`.

| Variable | Default | Meaning |
|---|---|---|
| `MQTT_HOST` | `localhost` | broker host (`mosquitto` inside docker-compose) |
| `MQTT_PORT` | `1883` | broker port |
| `MQTT_USER`, `MQTT_PASS` | — | broker user |
| `MQTT_TOPIC` | `pico/sensor/#` | topics of the firmware |
| `STATE_FILE` | `web/history.json` | readings saved here every 60 s, reloaded at start |
| `HTTP_HOST`, `HTTP_PORT` | `0.0.0.0`, `8080` | only for `python web/server.py` |

## Code

| File | Content |
|---|---|
| `app/main.py` | FastAPI app and endpoints (`create_app(connect=False)` for tests: no MQTT, no threads) |
| `app/store.py` | readings in memory: pairing temperature/humidity, cap 100, 10-min averages, save/load |
| `app/mqtt_client.py` | MQTT subscription, payload parsing |
| `app/config.py` | settings from environment / env files |
| `server.py` | starts uvicorn |
| `index.html` | dashboard (Chart.js) |
