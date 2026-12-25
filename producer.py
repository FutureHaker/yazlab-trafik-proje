import json
import os
import time
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory

from kafka import KafkaConsumer, KafkaProducer

from sim.demand import generate
from sim.metrics import summary_row
from sim.network import build, configuration
from sim.runtime import apply, sample, simulation


def main():
    config = configuration()
    scenario = os.getenv("SCENARIO", "surge")
    seed = int(os.getenv("SEED", "11"))
    mode = os.getenv("MODE", "adaptive")
    duration = int(os.getenv("DURATION", "600"))
    delay = float(os.getenv("STEP_DELAY", "1"))
    if mode not in ("fixed", "adaptive") or scenario not in config["demand_vph_per_lane"]:
        raise ValueError("Geçersiz mod veya senaryo")
    if duration <= 0 or delay < 0:
        raise ValueError("Geçersiz süre")
    broker = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    raw = os.getenv("RAW_TOPIC", "traffic.raw")
    applied = os.getenv("APPLIED_TOPIC", "traffic.applied")
    run = dict(run_id=uuid.uuid4().hex, scenario=scenario, mode=mode, seed=seed)
    print(run, flush=True)
    producer = KafkaProducer(bootstrap_servers=broker, acks="all",
                             value_serializer=lambda x: json.dumps(x).encode())
    commands = KafkaConsumer(os.getenv("COMMAND_TOPIC", "traffic.commands"), group_id=None,
                             bootstrap_servers=broker, auto_offset_reset="earliest",
                             enable_auto_commit=False, value_deserializer=json.loads)
    last = {}
    count, queue, delays = 0, 0, []
    try:
        with TemporaryDirectory() as work:
            folder = Path(work)
            routes = build(folder, config)
            generate(folder / "trips.rou.xml", routes, config, scenario, seed, duration)
            with simulation(folder, seed) as lanes:
                start = time.perf_counter()
                for second in range(1, duration + 1):
                    until = time.monotonic() + delay
                    rows = list(sample(lanes, run, second))
                    sent = [producer.send(raw, key=row["junction"].encode(), value=row) for row in rows]
                    for row, future in zip(rows, sent):
                        future.get(timeout=15)
                        count += 1
                        queue += row["queue"]
                    for batch in commands.poll(timeout_ms=10).values():
                        for message in batch:
                            event = apply(message.value, run, lanes, last, second)
                            if event:
                                delays.append(event["applied_ms"] - event["timestamp_ms"])
                                producer.send(applied, key=event["junction"].encode(), value=event).get(timeout=15)
                                print(event, flush=True)
                    time.sleep(max(0, until - time.monotonic()))
                elapsed = time.perf_counter() - start
            if os.getenv("RESULTS_DIR"):
                output = Path(os.environ["RESULTS_DIR"])
                output.mkdir(parents=True, exist_ok=True)
                result = summary_row(run, duration, folder, count, queue, delays, elapsed, len(lanes))
                path = output / (run["run_id"] + ".json")
                path.write_text(json.dumps(result), encoding="utf-8")
    finally:
        commands.close()
        producer.close()


if __name__ == "__main__":
    main()
