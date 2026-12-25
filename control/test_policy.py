import unittest

from control.policy import Controller


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.controller = Controller()

    def step(self, t, queue=8, plan="normal", junction="J1", mode="adaptive"):
        return self.controller.decide(dict(run_id="a", junction=junction, mode=mode,
                                           sim_time=t, queue=queue, plan=plan))

    def test_thresholds(self):
        self.assertEqual([self.controller.level(n) for n in (3, 4, 8)], ["low", "medium", "high"])

    def test_sequence(self):
        self.assertIsNone(self.step(5))
        self.assertIsNone(self.step(5))
        self.assertIsNone(self.step(15))
        self.assertIsNone(self.step(20, junction="J2"))
        self.assertEqual(self.step(20), "priority")
        self.assertIsNone(self.step(25, 3, "priority"))
        self.assertIsNone(self.step(80, 4, "priority"))
        self.assertEqual(self.step(85, 3, "priority"), "normal")

    def test_fixed(self):
        for t in range(5, 100, 5):
            self.assertIsNone(self.step(t, mode="fixed"))

    def test_side_priority(self):
        row = dict(run_id="s", junction="J1", mode="adaptive", queue=11,
                   main_queue=1, side_queue=10, plan="normal")
        self.assertIsNone(self.controller.decide(dict(row, sim_time=5)))
        self.assertEqual(self.controller.decide(dict(row, sim_time=10)), "cross")
