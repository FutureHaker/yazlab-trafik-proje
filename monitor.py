import time
from collections import deque
from threading import Lock

from .settings import LOCATION, CORRIDOR, NAMES


class Monitor:
    def __init__(self, replay=False):
        self.lock = Lock()
        self.replay = replay
        self.status = "Bağlanıyor"
        self.run_id = None
        self.latest_ms = -1
        self.received_at = 0
        self.history = {}
        self.changes = deque(maxlen=100)
        self.records = 0
        self.gaps = 0
        self.pending = {}

    def apply(self, row):
        change = dict(row, latency_ms=row["applied_ms"] - row["timestamp_ms"])
        if change not in self.changes:
            self.changes.append(change)

    def update(self, row):
        with self.lock:
            run = row["run_id"]
            if "applied_ms" in row:
                if run == self.run_id:
                    self.apply(row)
                elif row["timestamp_ms"] >= self.latest_ms:
                    self.pending.setdefault(run, deque(maxlen=100)).append(row)
                return
            if run != self.run_id:
                if row["timestamp_ms"] < self.latest_ms:
                    return
                self.run_id = run
                self.history.clear()
                self.changes.clear()
                self.records = self.gaps = 0
                for event in self.pending.pop(run, []):
                    self.apply(event)
            samples = self.history.setdefault(row["junction"], deque(maxlen=60))
            if samples:
                step = row["sim_time"] - samples[-1]["sim_time"]
                if step <= 0:
                    return
                self.gaps += step - 1
            samples.append(row)
            self.latest_ms = max(row["timestamp_ms"], self.latest_ms)
            self.received_at = time.monotonic()
            self.records += 1

    def snapshot(self):
        with self.lock:
            age = round(time.monotonic() - self.received_at, 1) if self.received_at else None
            changes = sorted(self.changes, key=lambda item: item["applied_ms"], reverse=True)
            junctions = []
            for junction, rows in sorted(self.history.items()):
                latest = dict(rows[-1], history=[[i["sim_time"], i["queue"]] for i in rows])
                applied = next((c for c in changes if c["junction"] == junction), None)
                if applied and applied.get("applied_time", applied["sim_time"]) >= latest["sim_time"]:
                    latest["plan"] = applied["plan"]
                junctions.append(latest)
            return dict(
                replay=self.replay, status=self.status, age=age,
                location=LOCATION, corridor=CORRIDOR, names=NAMES,
                junctions=junctions, changes=changes,
                records=self.records, gaps=self.gaps,
            )


