import json
import math

import paho.mqtt.client as mqtt


def _number(value):
    """A finite number (or a number as text); NaN, infinity and true/false are rejected."""
    if isinstance(value, bool):
        raise TypeError("boolean is not a reading")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("reading is not finite")
    return number


def parse_payload(raw):
    """Firmware payload, e.g. {"temperature": 25.65, "unit": "°C"} -> {"temperature": 25.65}."""
    try:
        payload = json.loads(raw.decode("utf-8", "replace"))
        return {k: _number(payload[k]) for k in ("temperature", "humidity") if k in payload}
    except (ValueError, TypeError, AttributeError, OverflowError):  # OverflowError: integer too big for a float
        return {}


def start_mqtt(store, settings):
    def on_connect(client, userdata, flags, reason_code, properties):
        store.mqtt_connected = not reason_code.is_failure
        print("MQTT:", reason_code)
        if not reason_code.is_failure:
            client.subscribe(settings.mqtt_topic)

    def on_disconnect(client, userdata, flags, reason_code, properties):
        store.mqtt_connected = False

    def on_message(client, userdata, msg):
        values = parse_payload(msg.payload)
        if values:
            store.add(values)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="web-dashboard")
    if settings.mqtt_user:
        client.username_pw_set(settings.mqtt_user, settings.mqtt_pass)
    client.on_connect, client.on_disconnect, client.on_message = on_connect, on_disconnect, on_message
    client.reconnect_delay_set(1, 10)
    client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=60)
    client.loop_start()
    return client
