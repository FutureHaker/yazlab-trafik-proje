import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sim.demand import generate
from sim.experiment import aggregate
from sim.metrics import summarize
from sim.network import build, configuration, coordinates
from sim.runtime import apply, sample, simulation


class NetworkTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.config = configuration()

    def test_coordinates(self):
        a, b, c = coordinates(self.config["signals"])
        self.assertTrue(85 < abs(a - b) < 88)
        self.assertTrue(76 < abs(b - c) < 79)

    def test_same_seed_same_vehicle_file(self):
        path = self.folder / "trips.xml"
        routes = {"avenue": ("A B", 3), "side": ("X Y", 1)}

        def vehicles(scenario, seed):
            generate(path, routes, self.config, scenario, seed, 600)
            return {v.get("id") for v in ET.parse(path).findall("vehicle")}

        normal = vehicles("normal", 11)
        self.assertEqual(normal, vehicles("normal", 11))
        self.assertNotEqual(normal, vehicles("normal", 22))
        for mode, direction in (("side", "side"), ("surge", "avenue")):
            extra = vehicles(mode, 11) - normal
            self.assertGreater(len(extra), 25)
            for vehicle in extra:
                route, second, lane = vehicle.split(".")
                self.assertEqual(direction, route)
                self.assertTrue(120 <= int(second) < 480)

    def test_sumo(self):
        routes = build(self.folder, self.config)
        generate(self.folder / "trips.rou.xml", routes, self.config, "normal", 11, 120)
        run = {"run_id": "test", "mode": "adaptive"}
        with simulation(self.folder, 11) as lanes:
            self.assertEqual(set(lanes), {"J1", "J2", "J3"})
            last = {}
            for t in range(1, 121):
                rows = list(sample(lanes, run, t))
                self.assertTrue(all(0 <= r["queue"] <= r["vehicles"] for r in rows))
                self.assertTrue(all(r["queue"] == r["main_queue"] + r["side_queue"] for r in rows))
                j1 = next(r for r in rows if r["junction"] == "J1")
                self.assertEqual(j1["plan"], "normal" if t <= 15 else ("priority" if t <= 75 else "cross"))
                if t in (15, 75):
                    command = {**j1, "plan": "priority" if t == 15 else "cross"}
                    self.assertIsNotNone(apply(command, run, lanes, last, t))
                    self.assertIsNone(apply(command, run, lanes, last, t))
        self.assertGreater(summarize(self.folder / "completed.xml")["throughput"], 0)

    def test_window_end(self):
        base = dict(waiting=5, occupancy=33, vehicles=4, speed=3, plan="normal", main_queue=2, side_queue=1)
        rows = [dict(base, sim_time=i, queue=i) for i in range(1, 6)]
        window = aggregate(rows)
        self.assertEqual((window["sim_time"], window["queue"], window["records"]), (5, 3, 5))

    @patch("sim.runtime.traci")
    def test_ignore_invalid_commands(self, client):
        run = {"run_id": "A", "mode": "adaptive"}
        command = dict(run_id="A", sim_time=15, junction="J1", plan="priority")
        for invalid in ({"run_id": "B"}, {"sim_time": 10}, {"sim_time": 20},
                        {"junction": "missing"}, {"plan": "bad"}):
            self.assertIsNone(apply({**command, **invalid}, run, ["J1"], {"J1": 10}, 15))
        run["mode"] = "fixed"
        self.assertIsNone(apply(command, run, ["J1"], {}, 15))
        client.trafficlight.setProgram.assert_not_called()
