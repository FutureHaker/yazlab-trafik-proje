import json
import os

from kafka import KafkaConsumer, KafkaProducer

from control.policy import Controller


def main():
    broker = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    consumer = KafkaConsumer(
        os.getenv("METRICS_TOPIC", "traffic.metrics"),
        bootstrap_servers=broker,
        group_id="traffic-control",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        value_deserializer=json.loads,
        max_poll_records=1,
    )
    producer = KafkaProducer(bootstrap_servers=broker, acks="all")
    controller = Controller()
    for message in consumer:
        row = message.value
        plan = controller.decide(row)
        if plan:
            command = {k: row[k] for k in ("run_id", "junction", "sim_time", "timestamp_ms")}
            command["plan"] = plan
            producer.send(os.getenv("COMMAND_TOPIC", "traffic.commands"),
                          key=row["junction"].encode(), value=json.dumps(command).encode()).get(timeout=15)
            print(command, flush=True)
        consumer.commit()


if __name__ == "__main__":
    main()
