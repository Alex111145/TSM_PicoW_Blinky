import json
import threading
import time
from collections import deque
from pathlib import Path

PERIOD_S = 600
HISTORY_MAX = 288
MISURE_MAX = 100
SAVE_S = 10  # the MCP server reads the readings from the state file, so keep it fresh


class Store:
    """Readings from the Pico: last MISURE_MAX temperature/humidity pairs and PERIOD_S averages for 48 h."""

    def __init__(self, state_file=None, clock=time.time):
        self.state_file = Path(state_file) if state_file else None
        self.clock = clock
        self.lock = threading.Lock()
        self.misure = deque(maxlen=MISURE_MAX)
        self.history = deque(maxlen=HISTORY_MAX)
        self.pending = {}
        self.window = {"t": [], "h": []}
        self.latest = {"temperature": None, "humidity": None, "ts": None}
        self.next_update = clock() + PERIOD_S
        self.mqtt_connected = False
        self.dirty = False

    def add(self, values):
        now = self.clock()
        with self.lock:
            self.latest.update(values)
            self.latest["ts"] = now
            self.dirty = True
            if "temperature" in values:
                self.window["t"].append(values["temperature"])
            if "humidity" in values:
                self.window["h"].append(values["humidity"])
            self.pending.update(values)
            if "temperature" in self.pending and "humidity" in self.pending:
                self.misure.append({"temperature": self.pending["temperature"],
                                    "humidity": self.pending["humidity"], "ts": now})
                self.pending.clear()
            if not self.history and self.latest["temperature"] is not None and self.latest["humidity"] is not None:
                self.history.append({"temperature": self.latest["temperature"],
                                     "humidity": self.latest["humidity"], "ts": now, "samples": 1})

    def aggregate(self):
        with self.lock:
            self.next_update += PERIOD_S
            if not self.window["t"] and not self.window["h"]:
                return
            avg = lambda v: round(sum(v) / len(v), 2) if v else None
            self.history.append({"temperature": avg(self.window["t"]), "humidity": avg(self.window["h"]),
                                 "ts": self.clock(), "samples": max(len(self.window["t"]), len(self.window["h"]))})
            self.window = {"t": [], "h": []}
            self.dirty = True

    def misure_list(self):
        with self.lock:
            return list(self.misure)

    def history_view(self):
        with self.lock:
            return {"mqtt": self.mqtt_connected, "period_s": PERIOD_S, "now": self.clock(),
                    "next_update": self.next_update, "last_rx": self.latest["ts"], "history": list(self.history)}

    def load(self):
        if not self.state_file:
            return
        try:
            data = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        oldest = self.clock() - HISTORY_MAX * PERIOD_S
        with self.lock:
            self.history.extend(p for p in data.get("history", []) if p.get("ts", 0) >= oldest)
            self.misure.extend(data.get("misure", []))
            self.latest["ts"] = data.get("last_rx")
            if self.misure:
                self.latest.update(temperature=self.misure[-1]["temperature"], humidity=self.misure[-1]["humidity"])
        print(f"History loaded: {len(self.history)} points, {len(self.misure)} readings")

    def save(self):
        if not self.state_file:
            return
        with self.lock:
            if not self.dirty:
                return
            body = json.dumps({"history": list(self.history), "misure": list(self.misure),
                               "last_rx": self.latest["ts"]})
            self.dirty = False
        tmp = self.state_file.with_suffix(".tmp")
        try:
            tmp.write_text(body, encoding="utf-8")
            tmp.replace(self.state_file)
        except OSError:
            self.dirty = True


def run_aggregator(store, stop):
    while not stop.wait(max(0.0, store.next_update - time.time())):
        store.aggregate()


def run_saver(store, stop):
    while not stop.wait(SAVE_S):
        store.save()
