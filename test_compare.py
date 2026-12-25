import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from compare import compare, metrics


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "runs.csv"
        self.rows = []
        for scenario in ("normal", "side", "surge"):
            for seed in (11, 22, 33):
                for mode in ("fixed", "adaptive"):
                    row = dict.fromkeys(metrics, 10 if mode == "fixed" else 8)
                    row.update(scenario=scenario, seed=seed, mode=mode, duration=600)
                    if mode == "fixed":
                        row.update(latency_ms="", changes=0)
                    self.rows.append(row)

    def calculate(self):
        with self.source.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.rows[0].keys())
            writer.writeheader()
            writer.writerows(self.rows)
        return {(s, m): (a, b, d) for s, m, a, b, d in compare(self.source)}

    def test_averages(self):
        self.rows[0]["waiting"] = 13
        result = self.calculate()
        self.assertEqual(result["normal", "waiting"][:2], (11, 8))
        self.assertAlmostEqual(result["side", "queue"][2], -20)
        self.assertEqual(result["normal", "latency_ms"], (None, 8, None))
        self.assertIsNone(result["surge", "changes"][2])

    def test_missing_pair(self):
        self.rows.pop()
        with self.assertRaises(ValueError):
            self.calculate()

    def test_duration(self):
        self.rows[-1]["duration"] = 60
        with self.assertRaises(ValueError):
            self.calculate()
