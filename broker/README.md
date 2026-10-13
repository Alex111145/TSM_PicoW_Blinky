# broker

Mosquitto MQTT broker between the Pico W and the web app. Port 1883, user and password required (anonymous clients are refused). Ticket T5. Owner: Person 3.

The password file `passwd` and `broker_credentials.env` are never committed (see `.gitignore`); only `broker_credentials.env.example` is.

## Files

| File | Content |
|---|---|
| `mosquitto.conf` | listener 1883 on all interfaces, `allow_anonymous false`, password file, log to stdout |
| `broker_credentials.env.example` | template for `MQTT_USER=` / `MQTT_PASS=` (copy to `broker_credentials.env`) |
| `firewall_hardening.ps1` | Windows: allow port 1883 only from the local subnet |
| `mqtt_monitor.ps1` | Windows: show all messages live (`mosquitto_sub` with the credentials file) |

## Run with Docker

`mosquitto.conf` points to `C:\Program Files\mosquitto\passwd` (Windows install). In a container the password file is `/mosquitto/config/passwd`, so change that line (or mount a copy of the config with the Linux path). Tested with `eclipse-mosquitto:2`:

```
# 1. create the password file (user "pico", password asked; -b user pass for scripts)
docker run --rm -it -v "$PWD/broker:/mosquitto/config" eclipse-mosquitto:2 mosquitto_passwd -c /mosquitto/config/passwd pico

# 2. start the broker
docker run -d --name mosquitto -p 1883:1883 -v "$PWD/broker:/mosquitto/config" eclipse-mosquitto:2
```

Mosquitto 2.1 warns that `passwd` must belong to the `mosquitto` user with mode `0700` ("future versions will refuse to load this file"); set owner and mode when building the compose setup (T12).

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
