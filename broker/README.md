# broker

Mosquitto MQTT broker between the Pico W and the web app. Port 1883, user and password required (anonymous clients are refused). Ticket T5. Owner: Person 3.

On Windows the password file `passwd` and `broker_credentials.env` are never committed (see `.gitignore`); only `broker_credentials.env.example` is.

## Files

| File | Content |
|---|---|
| `mosquitto.conf` | listener 1883 on all interfaces, `allow_anonymous false`, password file, log to stdout (Windows path of the password file) |
| `docker/mosquitto.conf` | same settings for docker-compose, password file `/mosquitto/data/passwd` (created in the container from `.env`) |
| `broker_credentials.env.example` | template for `MQTT_USER=` / `MQTT_PASS=` (copy to `broker_credentials.env`) |
| `firewall_hardening.ps1` | Windows: allow port 1883 only from the local subnet |
| `mqtt_monitor.ps1` | Windows: show all messages live (`mosquitto_sub` with the credentials file) |

## Run with Docker

`docker-compose.yml` in the repository root starts the broker together with the web app (see `web/README.md`, section "Run with Docker"). The only thing to prepare is `.env` in the repository root (copy `.env.example`): the broker takes `MQTT_USER` and `MQTT_PASS` from it, the web app uses the same values. Then `docker compose up --build`.

How the `mosquitto` service works:

- At every start its `command` creates `/mosquitto/data/passwd` from `MQTT_USER` and `MQTT_PASS` with `mosquitto_passwd -c -b`, sets owner `mosquitto` (UID 1883) and mode 0700, then runs `exec mosquitto`. No password file on the host, nothing to mount, and no permission warnings (a file bind-mounted from Windows would be world readable and owned by root, and future Mosquitto versions refuse such a file). Without `MQTT_USER` or `MQTT_PASS` compose stops with an error.
- `docker/mosquitto.conf`: the same settings as `mosquitto.conf`, only the password file is `/mosquitto/data/passwd`.
- Healthcheck: `nc -z 127.0.0.1 1883` (not `localhost`, which resolves to IPv6 while the listener is IPv4 only). The web app has `depends_on: condition: service_healthy`, so it starts only when the broker accepts connections; the web app has its own healthcheck on `/api/history`.
- After changing the password in `.env`: `docker compose up -d` (the container is recreated with the new values).

Tested on 16 Nov 2026 with `eclipse-mosquitto:2` (then 2.1.2), `docker compose up --build` and the real Pico W: the broker starts, the web app connects (`"mqtt": true` in `/api/history`), readings arrive in `/misure`, anonymous clients get "not authorised", the readings survive a restart of `web`. Checked again on 17 Nov 2026 after the changes above: both containers `healthy`, no warnings in the broker log, `/mosquitto/data/passwd` is `-rwx------ mosquitto mosquitto`, right user and password connect, anonymous clients and a wrong password get "not authorised".

The compose file now pins `eclipse-mosquitto:2.0.20`. Checked on 2 Dec 2026 with this image (`docker compose up --build --wait`): both containers `healthy`, `"mqtt": true` in `/api/history`, a publish with the credentials arrives in `/misure`, an anonymous publish gets "not authorised".

Broker alone, without the web app: `docker compose up mosquitto`.

## Run on Windows

Install Mosquitto (runs as a service), create the user with `mosquitto_passwd -c "C:\Program Files\mosquitto\passwd" pico`, use `mosquitto.conf` from this folder.

## Check that it works

```
mosquitto_sub -h localhost -u pico -P PASS -t "pico/sensor/#" -v     # terminal 1
mosquitto_pub -h localhost -u pico -P PASS -t pico/sensor/test -m hi  # terminal 2 -> appears in terminal 1
mosquitto_pub -h localhost -t pico/sensor/test -m hi                  # no user -> "not authorised"
```

## Clients

| Client | Topics | Credentials |
|---|---|---|
| Pico W | publishes `pico/sensor/temperature`, `pico/sensor/humidity`; `pico/sensor/enable` turns publishing on/off | set in the Pico's USB shell: `mqttclient set broker/user/pass` (saved in flash) |
| web app | subscribes `pico/sensor/#` | `MQTT_HOST`, `MQTT_USER`, `MQTT_PASS` (see `web/README.md`) |

Payload format: see `web/README.md`, section Interfaces.
