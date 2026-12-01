"""Integration tests: the data path of the backend with real components working together.
MQTT callbacks -> parse_payload -> Store -> HTTP API, and Store -> state file -> Store after a restart.
Only the paho client is replaced (no broker); the test calls its callbacks like paho would."""
import json
from types import SimpleNamespace

from conftest import StubClock
from fastapi.testclient import TestClient

import app.mqtt_client as mqtt_client
from app.config import Settings
from app.main import create_app
from app.store import HISTORY_MAX, PERIOD_S, Store

OK = SimpleNamespace(is_failure=False)
REFUSED = SimpleNamespace(is_failure=True)


class SpyMqttClient:
    """Spy for paho.mqtt.client.Client: never opens a connection, records what start_mqtt sets up (credentials, address, subscriptions); the test asserts on it."""

    def __init__(self, *args, **kwargs):
        self.credentials = None
        self.address = None
        self.subscribed = []

    def username_pw_set(self, user, password):
        self.credentials = (user, password)

    def reconnect_delay_set(self, min_delay, max_delay):
        pass

    def connect_async(self, host, port, keepalive):
        self.address = (host, port)

    def loop_start(self):
        pass

    def subscribe(self, topic):
        self.subscribed.append(topic)


def message(topic, payload):
    return SimpleNamespace(topic=topic, payload=payload)


def test_mqtt_messages_reach_the_http_api(monkeypatch):
    monkeypatch.setattr(mqtt_client.mqtt, "Client", SpyMqttClient)
    clock = StubClock()
    store = Store(clock=clock)
    settings = Settings(mqtt_host="mosquitto", mqtt_user="pico", mqtt_pass="test")

    client = mqtt_client.start_mqtt(store, settings)
    assert client.address == ("mosquitto", 1883) and client.credentials == ("pico", "test")

    client.on_connect(client, None, None, OK, None)
    assert client.subscribed == ["pico/sensor/#"] and store.mqtt_connected

    client.on_message(client, None, message("pico/sensor/temperature", b'{"temperature": 22.5, "unit": "C"}'))
    client.on_message(client, None, message("pico/sensor/humidity", b"broken"))  # ignored
    client.on_message(client, None, message("pico/sensor/humidity", b'{"humidity": 45.0, "unit": "%"}'))

    api = TestClient(create_app(store=store, settings=settings, connect=False))
    assert api.get("/misure").json() == [{"temperature": 22.5, "humidity": 45.0, "ts": clock.t}]
    history = api.get("/api/history").json()
    assert history["mqtt"] is True and history["last_rx"] == clock.t

    client.on_disconnect(client, None, None, OK, None)
    assert api.get("/api/history").json()["mqtt"] is False


def test_refused_connection_does_not_subscribe(monkeypatch):
    monkeypatch.setattr(mqtt_client.mqtt, "Client", SpyMqttClient)
    store = Store(clock=StubClock())

    client = mqtt_client.start_mqtt(store, Settings())
    client.on_connect(client, None, None, REFUSED, None)

    assert client.subscribed == [] and not store.mqtt_connected
    assert client.credentials is None  # no user configured: anonymous


def test_readings_survive_a_restart(tmp_path):
    clock = StubClock()
    state_file = tmp_path / "history.json"
    before = Store(state_file, clock)
    before.add({"temperature": 22.5})
    before.add({"humidity": 45.0})
    before.save()

    after = Store(state_file, clock)  # e.g. the web container restarted
    after.load()

    assert after.misure_list() == before.misure_list()
    assert after.history_view()["last_rx"] == clock.t


def test_history_older_than_48_hours_is_dropped_on_load(tmp_path):
    clock = StubClock()
    state_file = tmp_path / "history.json"
    oldest = clock.t - HISTORY_MAX * PERIOD_S  # exactly 48 h ago: still kept
    state_file.write_text(json.dumps({"history": [
        {"temperature": 10.0, "humidity": 30.0, "ts": oldest - 1, "samples": 1},
        {"temperature": 15.0, "humidity": 35.0, "ts": oldest, "samples": 1},
        {"temperature": 21.0, "humidity": 45.0, "ts": clock.t - PERIOD_S, "samples": 60},
    ], "misure": [], "last_rx": None}), encoding="utf-8")

    store = Store(state_file, clock)
    store.load()

    assert [p["temperature"] for p in store.history_view()["history"]] == [15.0, 21.0]


def test_broken_state_file_starts_empty(tmp_path):
    state_file = tmp_path / "history.json"
    state_file.write_text("{ not json", encoding="utf-8")

    store = Store(state_file, StubClock())
    store.load()

    assert store.misure_list() == [] and store.history_view()["history"] == []
