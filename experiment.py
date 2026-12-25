import csv
import json
import os
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from control.policy import Controller
from sim.demand import generate
from sim.metrics import summary_row
from sim.network import build, configuration
from sim.runtime import apply, sample, simulation


def aggregate(rows):
    values = {key: mean(row[key] for row in rows)
              for key in ("queue", "main_queue", "side_queue", "waiting", "speed", "occupancy", "vehicles")}
    return {**rows[-1], **values, "records": len(rows)}


def run_trial(folder, run, duration):
    control = Controller()
    pending, last = defaultdict(list), {}
    history, windows, delays = [], [], []
    count, queue = 0, 0
    with simulation(folder, run["seed"]) as lanes:
        start = time.perf_counter()
        for second in range(1, duration + 1):
            for row in sample(lanes, run, second):
                history.append(row)
                count += 1
                queue += row["queue"]
                rows = pending[row["junction"]]
                rows.append(row)
                if len(rows) < control.window:
                    continue
                window = aggregate(rows)
                rows.clear()
                windows.append(window)
                plan = control.decide(window)
                if plan:
                    command = {k: window[k] for k in ("run_id", "junction", "sim_time", "timestamp_ms")}
                    event = apply({**command, "plan": plan}, run, lanes, last, second)
                    if event:
                        history.append(event)
                        delays.append(event["applied_ms"] - event["timestamp_ms"])
        elapsed = time.perf_counter() - start
    summary = summary_row(run, duration, folder, count, queue, delays, elapsed, len(lanes))
    return summary, windows, history


def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    config = configuration()
    duration = int(os.getenv("DURATION", "600"))
    seeds = [int(s) for s in os.getenv("SEEDS", "11,22,33").split(",")]
    output = Path(os.getenv("RESULTS_DIR", "results"))
    output.mkdir(exist_ok=True, parents=True)
    summaries, windows = [], []
    with TemporaryDirectory() as work:
        folder = Path(work)
        routes = build(folder, config)
        for scenario in ("normal", "side", "surge"):
            for seed in seeds:
                generate(folder / "trips.rou.xml", routes, config, scenario, seed, duration)
                for mode in ("fixed", "adaptive"):
                    run = dict(run_id=f"{scenario}-{seed}-{mode}", scenario=scenario, mode=mode, seed=seed)
                    result, records, history = run_trial(folder, run, duration)
                    print(result, flush=True)
                    summaries.append(result)
                    windows.extend(records)
    write_rows(output / "runs.csv", summaries)
    write_rows(output / "windows.csv", windows)
    with (output / "replay.ndjson").open("w", encoding="utf-8") as file:
        for event in history:
            file.write(json.dumps(event) + "\n")


if __name__ == "__main__":
    main()
