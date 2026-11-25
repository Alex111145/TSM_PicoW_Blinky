"""Unit tests: the Store alone (pairing, limit of 100 readings, 10-min averages), with a fake clock. No file, no MQTT."""
from conftest import StubClock

from app.store import MISURE_MAX, PERIOD_S, Store


def test_temperature_and_humidity_are_paired():
    clock = StubClock()
    store = Store(clock=clock)

    store.add({"temperature": 22.5})
    assert store.misure_list() == []  # half a reading is not a reading

    clock.t += 2
    store.add({"humidity": 45.0})
    assert store.misure_list() == [{"temperature": 22.5, "humidity": 45.0, "ts": clock.t}]


def test_only_the_last_100_readings_are_kept():
    store = Store(clock=StubClock())
    for i in range(MISURE_MAX + 50):
        store.add({"temperature": float(i)})
        store.add({"humidity": 40.0})

    misure = store.misure_list()
    assert len(misure) == MISURE_MAX
    assert misure[0]["temperature"] == 50.0  # the oldest ones were dropped
    assert misure[-1]["temperature"] == MISURE_MAX + 49.0


def test_aggregate_adds_the_average_of_the_period():
    clock = StubClock()
    store = Store(clock=clock)
    store.add({"temperature": 20.0})
    store.add({"humidity": 40.0})
    store.add({"temperature": 22.0})
    first_update = store.next_update

    clock.t += PERIOD_S
    store.aggregate()

    point = store.history_view()["history"][-1]
    assert point == {"temperature": 21.0, "humidity": 40.0, "ts": clock.t, "samples": 2}
    assert store.next_update == first_update + PERIOD_S


def test_aggregate_without_readings_adds_no_point():
    store = Store(clock=StubClock())
    first_update = store.next_update

    store.aggregate()

    assert store.history_view()["history"] == []
    assert store.next_update == first_update + PERIOD_S  # the next period still starts
