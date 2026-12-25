import csv
import sys
from pathlib import Path
from statistics import mean

metrics = "waiting queue travel_time throughput speed stops changes latency_ms records_per_second continuity".split()


def compare(source):
    with source.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    if len({r["duration"] for r in rows}) != 1:
        raise ValueError("Süreleri kontrol edin")
    for scenario in ("normal", "side", "surge"):
        groups = [[r for r in rows if r["scenario"] == scenario and r["mode"] == mode]
                  for mode in ("fixed", "adaptive")]
        seeds = [sorted(r["seed"] for r in group) for group in groups]
        if seeds[0] != seeds[1] or len(set(seeds[0])) < 3 or len(set(seeds[0])) != len(seeds[0]):
            raise ValueError(f"Eşleşmeyen veya eksik deney: {scenario}")
        for metric in metrics:
            averages = []
            for group in groups:
                values = [float(r[metric]) for r in group if r[metric] != ""]
                averages.append(mean(values) if values else None)
            a, b = averages
            delta = 100 * (b / a - 1) if a and b is not None else None
            yield scenario, metric, a, b, delta


if __name__ == "__main__":
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "results/runs.csv")
    records = list(compare(source))
    with source.with_name("comparison.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["scenario", "metric", "fixed", "adaptive", "change_pct"])
        writer.writerows(records)
