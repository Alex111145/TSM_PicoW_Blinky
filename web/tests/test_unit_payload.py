"""Unit tests: parse_payload of the MQTT subscriber. A pure function, so no test double is needed."""
import pytest

from app.mqtt_client import parse_payload


def test_firmware_payloads():
    assert parse_payload('{"temperature": 25.65, "unit": "°C"}'.encode()) == {"temperature": 25.65}
    assert parse_payload(b'{"humidity": 43.63, "unit": "%"}') == {"humidity": 43.63}


def test_number_as_text_is_converted():
    assert parse_payload(b'{"temperature": "22.5"}') == {"temperature": 22.5}


@pytest.mark.parametrize("raw", [
    b"",                           # empty message
    b"not json",
    b"\xff\xfe",                   # not UTF-8
    b"null",
    b"[22.5, 45.0]",               # JSON, but not an object
    b'{"pressure": 1013}',         # no field we use
    b'{"temperature": "warm"}',    # not a number
    b'{"temperature": null}',
    b'{"temperature": NaN}',       # Python's json accepts NaN and Infinity, /misure could not send them
    b'{"temperature": Infinity}',
    b'{"humidity": -Infinity}',
    b'{"temperature": "nan"}',     # also as text
    b'{"humidity": "inf"}',
    b'{"humidity": true}',         # a boolean is not a reading (float(True) would be 1.0)
    b'{"temperature": 1' + b'0' * 400 + b'}',  # integer too big for a float (OverflowError)
])
def test_invalid_payload_is_ignored(raw):
    assert parse_payload(raw) == {}
