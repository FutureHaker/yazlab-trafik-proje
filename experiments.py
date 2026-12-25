import csv
import json
import os
import subprocess
import time
from pathlib import Path


def compose(*args, capture=False):
    return subprocess.run(["docker", "compose", *args], check=True,
                          stdout=subprocess.PIPE if capture else None, text=True).stdout


def flow(run):
    sql = f"""
        SELECT sum(records) AS n,
          sum(records)*1000/greatest(1,max(received_ms)-min(timestamp_ms)+1000) AS rate
        FROM traffic FINAL WHERE kind='window' AND run_id='{run}'
        FORMAT JSONEachRow
    """
    output = compose("exec", "-T", "clickhouse", "sh", "-c",
                     'clickhouse-client --user traffic --password "$CLICKHOUSE_PASSWORD" --query "$1"',
                     "sh", sql, capture=True)
    return json.loads(output)


def main():
    folder = Path("results/live")
    folder.mkdir(exist_ok=True, parents=True)
    compose("build", "simulation")
    compose("up", "-d", "--build", "spark", "control", "archive", "dashboard", "grafana")
    seeds = os.getenv("SEEDS", "11,22,33").split(",")
    with (folder / "runs.csv").open("w", newline="", encoding="utf-8") as out:
        writer = None
        for scenario in ("normal", "side", "surge"):
            for seed in seeds:
                for mode in ("fixed", "adaptive"):
                    before = set(folder.glob("*.json"))
                    compose("run", "--rm", "--no-deps", "-e", "SCENARIO=" + scenario,
                            "-e", "MODE=" + mode, "-e", "SEED=" + seed, "simulation")
                    path, = set(folder.glob("*.json")) - before
                    row = json.loads(path.read_text(encoding="utf-8"))
                    expected = 3 * row["duration"]
                    for attempt in range(30):
                        stats = flow(row["run_id"])
                        if int(stats["n"]) == expected:
                            break
                        time.sleep(2)
                    row["continuity"] = int(stats["n"]) / expected
                    row["records_per_second"] = stats["rate"]
                    if writer is None:
                        writer = csv.DictWriter(out, fieldnames=row)
                        writer.writeheader()
                    writer.writerow(row)
                    out.flush()


if __name__ == "__main__":
    main()
