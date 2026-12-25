import json
import tempfile
import unittest
from pathlib import Path
from threading import Thread
from urllib.request import urlopen

from dashboard.__main__ import Handler, ThreadingHTTPServer, replay
from dashboard.monitor import Monitor


def sample(t, junction="J1", run="A"):
    return dict(run_id=run, sim_time=t, timestamp_ms=t * 1000, junction=junction,
                queue=4, main_queue=1, side_queue=3, waiting=2.5, speed=7.4, occupancy=12.6, vehicles=8, plan="normal",
                mode="adaptive", scenario="surge", seed=33)


class DashboardTest(unittest.TestCase):
    def test_side_priority(self):
        monitor = Monitor()
        monitor.update(sample(5))
        monitor.update(dict(sample(5), applied_ms=5100, applied_time=5, plan="cross"))
        row = monitor.snapshot()["junctions"][0]
        self.assertEqual((row["main_queue"], row["side_queue"], row["plan"]), (1, 3, "cross"))

    def test_order_and_missing_records(self):
        monitor = Monitor()
        for t in (1, 2, 2, 1, 4):
            monitor.update(sample(t))
        state = monitor.snapshot()
        self.assertEqual((state["records"], state["gaps"]), (3, 1))
        for t in range(5, 70):
            monitor.update(sample(t))
        self.assertEqual(len(monitor.snapshot()["junctions"][0]["history"]), 60)

    def test_late_run_and_early_change(self):
        monitor = Monitor()
        event = dict(sample(5), applied_ms=6240, applied_time=6, plan="priority")
        monitor.update(event)
        monitor.update(sample(6))
        monitor.update(event)
        self.assertEqual([c["latency_ms"] for c in monitor.snapshot()["changes"]], [1240])
        self.assertEqual(monitor.snapshot()["junctions"][0]["plan"], "priority")
        monitor.update(sample(8, run="B"))
        monitor.update(sample(7))
        state = monitor.snapshot()
        self.assertEqual(state["changes"], [])
        self.assertEqual(state["junctions"][0]["run_id"], "B")

    def test_replay_and_http(self):
        monitor = Monitor(replay=True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.ndjson"
            path.write_text("\n".join(json.dumps(sample(1, j)) for j in ("J1", "J2", "J3")))
            replay(monitor, path, 100)
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.monitor = monitor
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                for route in ["/", "/style.css", "/app.js", "/healthz", "/api/state"]:
                    with urlopen(base + route, timeout=3) as response:
                        self.assertEqual(response.status, 200)
                        if route == "/api/state":
                            state = json.load(response)
                            self.assertEqual(len(state["junctions"]), 3)
                            self.assertEqual(state["status"], "Tekrar bitti")
            finally:
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    unittest.main()
