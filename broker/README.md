# broker

Mosquitto MQTT broker between the Pico W and the web app. Port 1883, user and password required (anonymous clients are refused). Ticket T5. Owner: Person 3.

The password file `passwd` and `broker_credentials.env` are never committed (see `.gitignore`); only `broker_credentials.env.example` is.

## Files

| File | Content |
|---|---|
| `mosquitto.conf` | listener 1883 on all interfaces, `allow_anonymous false`, password file, log to stdout (Windows path of the password file) |
| `docker/mosquitto.conf` | same settings for docker-compose, Linux path `/mosquitto/config/passwd` |
| `broker_credentials.env.example` | template for `MQTT_USER=` / `MQTT_PASS=` (copy to `broker_credentials.env`) |
| `firewall_hardening.ps1` | Windows: allow port 1883 only from the local subnet |
| `mqtt_monitor.ps1` | Windows: show all messages live (`mosquitto_sub` with the credentials file) |

## Run with Docker

`docker-compose.yml` in the repository root starts the broker together with the web app (see `web/README.md`, section "Run with Docker"). The broker uses `docker/mosquitto.conf`: the same settings as `mosquitto.conf`, only the password file has the Linux path `/mosquitto/data/passwd`.

`broker/docker/passwd` is mounted read-only at `/mosquitto/config/passwd`. On Windows a bind-mounted file is world readable and owned by root, and `chmod`/`chown` have no effect on it; Mosquitto 2.1 warns about this and future versions refuse such a file. So the `command` of the `mosquitto` service first copies it with `install -m 0700 -o 1883 -g 1883` to `/mosquitto/data/passwd` (owner `mosquitto`, mode 0700) and then starts `mosquitto`. After changing the password file, run `docker compose restart mosquitto`.

Create the password file **once, before** the first `docker compose up` (from the repository root; user `pico`, the password is asked; `-b pico PASS` instead of `pico` for scripts):

```
docker run --rm -it -v "$PWD/broker/docker:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd -c /mosquitto/config/passwd pico
```

Without this step Docker creates an empty folder `broker/docker/passwd` and the broker does not start (delete the folder and run the command). The same user and password go into `.env` (`MQTT_USER`, `MQTT_PASS`) for the web app and into the Pico (`mqttclient set ...`, see below). `broker/docker/passwd` is never committed (`broker/.gitignore`).

Tested on 16 Nov 2026 with `eclipse-mosquitto:2` (2.1.2) and `docker compose up --build`: the broker starts, the web app connects (`"mqtt": true` in `/api/history`), readings published with user and password arrive in `/misure`, anonymous clients get "not authorised", and the readings survive a restart of `web`. Without the password file the broker restarts in a loop because `install` cannot copy it. Checked again on 17 Nov 2026: no permission warnings in the log, `/mosquitto/data/passwd` is `-rwx------ mosquitto mosquitto`, a client with the right user and password connects, anonymous clients and a wrong password get "not authorised".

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
