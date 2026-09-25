import json
import socket
import threading
import time
from collections import deque
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

import paho.mqtt.client as mqtt

HERE = Path(__file__).resolve().parent
CRED_FILE = HERE.parent / "broker" / "broker_credentials.env"
STATE_FILE = HERE / "history.json"
BROKER, BROKER_PORT, TOPIC = "localhost", 1883, "pico/sensor/#"
HTTP_PORT = 8080
PERIOD_S = 600
HISTORY_MAX = 288
MISURE_MAX = 100
SAVE_S = 60

history = deque(maxlen=HISTORY_MAX)
misure = deque(maxlen=MISURE_MAX)
pending = {}
window = {"t": [], "h": []}
latest = {"temperature": None, "humidity": None, "ts": None}
schedule = {"next": time.time() + PERIOD_S}
lock = threading.Lock()
mqtt_state = {"connected": False}
state = {"dirty": False}


def read_credentials():
    cred = {}
    for line in CRED_FILE.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            cred[k.strip()] = v.strip()
    return cred["MQTT_USER"], cred["MQTT_PASS"]


def on_connect(client, userdata, flags, reason_code, properties):
    mqtt_state["connected"] = not reason_code.is_failure
    print("MQTT:", reason_code)
    if not reason_code.is_failure:
        client.subscribe(TOPIC)


def on_disconnect(client, userdata, flags, reason_code, properties):
    mqtt_state["connected"] = False


def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8", "replace"))
        values = {k: float(payload[k]) for k in ("temperature", "humidity") if k in payload}
    except (ValueError, TypeError):
        return
    if not values:
        return
    now = time.time()
    with lock:
        latest.update(values)
        latest["ts"] = now
        state["dirty"] = True
        if "temperature" in values:
            window["t"].append(values["temperature"])
        if "humidity" in values:
            window["h"].append(values["humidity"])
        pending.update(values)
        if "temperature" in pending and "humidity" in pending:
            misure.append({"temperature": pending["temperature"], "humidity": pending["humidity"], "ts": now})
            pending.clear()
        if not history and latest["temperature"] is not None and latest["humidity"] is not None:
            history.append({"temperature": latest["temperature"], "humidity": latest["humidity"], "ts": now, "samples": 1})


def aggregator():
    while True:
        time.sleep(max(0.0, schedule["next"] - time.time()))
        with lock:
            schedule["next"] += PERIOD_S
            if not window["t"] and not window["h"]:
                continue
            avg = lambda v: round(sum(v) / len(v), 2) if v else None
            history.append({"temperature": avg(window["t"]), "humidity": avg(window["h"]),
                            "ts": time.time(), "samples": max(len(window["t"]), len(window["h"]))})
            window.update(t=[], h=[])
            state["dirty"] = True


def load_state():
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    oldest = time.time() - HISTORY_MAX * PERIOD_S
    history.extend(p for p in data.get("history", []) if p.get("ts", 0) >= oldest)
    misure.extend(data.get("misure", []))
    latest["ts"] = data.get("last_rx")
    if misure:
        latest.update(temperature=misure[-1]["temperature"], humidity=misure[-1]["humidity"])
    print(f"Storico caricato: {len(history)} punti, {len(misure)} misure")


def saver():
    while True:
        time.sleep(SAVE_S)
        with lock:
            if not state["dirty"]:
                continue
            body = json.dumps({"history": list(history), "misure": list(misure), "last_rx": latest["ts"]})
            state["dirty"] = False
        tmp = STATE_FILE.with_suffix(".tmp")
        try:
            tmp.write_text(body, encoding="utf-8")
            tmp.replace(STATE_FILE)
        except OSError:
            state["dirty"] = True


class DualStackServer(ThreadingHTTPServer):
    address_family = socket.AF_INET6
    daemon_threads = True

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_body(self, body, ctype, code=200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self.send_body((HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/history":
            with lock:
                body = {"mqtt": mqtt_state["connected"], "period_s": PERIOD_S, "now": time.time(),
                        "next_update": schedule["next"], "last_rx": latest["ts"], "history": list(history)}
            self.send_body(json.dumps(body).encode(), "application/json")
        elif path == "/misure":
            with lock:
                body = list(misure)
            self.send_body(json.dumps(body).encode(), "application/json")
        else:
            self.send_body(b"not found", "text/plain", 404)


def main():
    load_state()
    user, password = read_credentials()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="web-dashboard")
    client.username_pw_set(user, password)
    client.on_connect, client.on_disconnect, client.on_message = on_connect, on_disconnect, on_message
    client.reconnect_delay_set(1, 10)
    client.connect_async(BROKER, BROKER_PORT, keepalive=60)
    client.loop_start()
    threading.Thread(target=aggregator, daemon=True).start()
    threading.Thread(target=saver, daemon=True).start()

    server = DualStackServer(("::", HTTP_PORT), Handler)
    print(f"Dashboard su http://localhost:{HTTP_PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
