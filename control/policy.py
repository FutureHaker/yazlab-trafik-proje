import os
from collections import deque


class Controller:
    def __init__(self):
        self.low = float(os.getenv("LOW_QUEUE", "3"))
        self.high = float(os.getenv("HIGH_QUEUE", "8"))
        self.required = int(os.getenv("HIGH_WINDOWS", "2"))
        self.interval = int(os.getenv("MIN_INTERVAL", "60"))
        self.window = int(os.getenv("WINDOW_SECONDS", "5"))
        if not 0 <= self.low < self.high or min(self.required, self.window) < 1 or self.interval < 0:
            raise ValueError("Geçersiz kontrol parametreleri")
        self.state = {}
        self.history = {}

    def level(self, queue):
        if queue >= self.high:
            return "high"
        if queue <= self.low:
            return "low"
        return "medium"

    def decide(self, row):
        if row["mode"] != "adaptive":
            return None
        key = row["run_id"], row["junction"]
        t = row["sim_time"]
        last, count, changed, target = self.state.get(key, (0, 0, -self.interval, row["plan"]))
        if t <= last:
            return None
        history = self.history.setdefault(key, deque(maxlen=max(1, 60 // self.window)))
        level = self.level(row["queue"])
        if t - last != self.window:
            count = 0
            history.clear()
        history.append((row.get("main_queue", row["queue"]), row.get("side_queue", 0)))
        count = count + 1 if level == "high" else 0
        command = None
        if t - changed >= self.interval and target == row["plan"]:
            if count >= self.required:
                main = sum(q[0] for q in history)
                side = sum(q[1] for q in history)
                desired = "priority" if main >= side else "cross"
                if desired != target:
                    command = desired
            elif target != "normal" and level == "low":
                command = "normal"
        if command:
            target, changed, count = command, t, 0
        self.state[key] = t, count, changed, target
        return command
