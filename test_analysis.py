import json
import unittest

from pyspark.sql import SparkSession

from analysis import metrics


def sample(t, junction="J1", run="a"):
    return (json.dumps(dict(
        run_id=run, junction=junction, sim_time=t, scenario="surge", mode="adaptive",
        seed=3, timestamp_ms=1000 * t, queue=t, waiting=t / 2, speed=5, occupancy=10,
        main_queue=t // 2, side_queue=t - t // 2, vehicles=15,
        plan="cross" if t >= 10 else ("priority" if t >= 5 else "normal"),
    )),)


class MetricsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = SparkSession.builder.master("local[2]").config("spark.ui.enabled", "false").getOrCreate()

    @classmethod
    def tearDownClass(cls):
        cls.spark.stop()

    def test_boundaries_and_isolation(self):
        rows = [sample(t) for t in range(11, 0, -1)]
        rows += [sample(t, "J2") for t in range(1, 6)]
        rows += [sample(t, run="b") for t in (1, 1, 2, 3, 5)] + [("broken",)]
        output = metrics(self.spark.createDataFrame(rows, ["value"]), 5).orderBy("junction", "sim_time").collect()
        self.assertEqual([(r.junction, r.sim_time, r.queue) for r in output],
                         [("J1", 5, 3), ("J1", 10, 8), ("J2", 5, 3)])
        self.assertEqual((output[0].waiting, output[0].records, output[0].timestamp_ms, output[0].plan),
                         (1.5, 5, 5000, "priority"))
        self.assertEqual((output[0].main_queue, output[0].side_queue), (1.2, 1.8))
        self.assertEqual((output[1].main_queue, output[1].side_queue, output[1].plan), (3.8, 4.2, "cross"))


if __name__ == "__main__":
    unittest.main()
