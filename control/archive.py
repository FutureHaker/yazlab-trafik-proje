import json
import os
import time
from urllib.request import Request, urlopen

from kafka import KafkaConsumer

url = os.getenv("CLICKHOUSE_URL", "http://clickhouse:8123")
headers = {"X-ClickHouse-User": "traffic", "X-ClickHouse-Key": os.environ["CH_PASSWORD"]}


def execute(sql):
    with urlopen(Request(url, data=sql.encode(), headers=headers), timeout=10) as response:
        response.read()


def main():
    execute("""CREATE TABLE IF NOT EXISTS traffic (
        run_id String, junction String, sim_time UInt32, plan String, kind String,
        queue Float64, main_queue Float64, side_queue Float64,
        waiting Float64, speed Float64, occupancy Float64,
        timestamp_ms Int64, applied_ms Int64, records UInt32, received_ms Int64
    ) ENGINE=ReplacingMergeTree(received_ms) ORDER BY (run_id, kind, junction, sim_time)""")
    metrics = os.environ["METRICS_TOPIC"]
    consumer = KafkaConsumer(metrics, os.environ["APPLIED_TOPIC"],
        bootstrap_servers=os.environ["KAFKA_BOOTSTRAP_SERVERS"],
        group_id="traffic-archive", auto_offset_reset="earliest",
        enable_auto_commit=False, value_deserializer=json.loads)
    while True:
        rows = []
        for batch in consumer.poll(timeout_ms=500).values():
            for event in batch:
                row = event.value
                row["kind"] = "window" if event.topic == metrics else "change"
                row["received_ms"] = time.time_ns() // 1000000
                rows.append(json.dumps(row))
        if rows:
            execute("INSERT INTO traffic SETTINGS input_format_skip_unknown_fields=1 FORMAT JSONEachRow\n" + "\n".join(rows))
            consumer.commit()


if __name__ == "__main__":
    main()
