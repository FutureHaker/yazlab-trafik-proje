import os

from pyspark.sql import SparkSession, functions as F

SCHEMA = """
    run_id STRING, junction STRING, sim_time LONG, scenario STRING, mode STRING,
    seed LONG, timestamp_ms LONG, queue LONG, waiting DOUBLE, speed DOUBLE,
    occupancy DOUBLE, vehicles LONG, plan STRING, main_queue LONG, side_queue LONG
"""


def metrics(raw, seconds):
    if seconds < 1:
        raise ValueError("WINDOW_SECONDS pozitif olmalı")
    samples = raw.select(F.from_json(F.col("value").cast("string"), SCHEMA).alias("row")).select("row.*")
    samples = samples.dropna().where(
        "sim_time >= 1 AND timestamp_ms > 0 AND vehicles >= 0 AND main_queue >= 0 "
        "AND side_queue >= 0 AND queue = main_queue + side_queue"
    )
    timed = samples.withColumn("instant", F.timestamp_seconds(F.col("sim_time") - 1))
    groups = timed.groupBy(
        "run_id", "junction", "scenario", "mode", "seed",
        F.window("instant", f"{seconds} seconds"),
    )
    values = groups.agg(
        F.size(F.collect_set("sim_time")).alias("records"),
        F.count("*").alias("rows"),
        F.max("sim_time").alias("sim_time"),
        F.max_by("timestamp_ms", "sim_time").alias("timestamp_ms"),
        F.max_by("plan", "sim_time").alias("plan"),
        *(F.avg(name).alias(name) for name in [
            "queue", "main_queue", "side_queue", "waiting", "speed", "occupancy", "vehicles"
        ]),
    )
    return values.where((F.col("records") == seconds) & (F.col("rows") == seconds)).drop("window", "rows")


def main():
    servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    source = os.getenv("RAW_TOPIC", "traffic.raw")
    target = os.getenv("METRICS_TOPIC", "traffic.metrics")
    seconds = int(os.getenv("WINDOW_SECONDS", "5"))
    spark = SparkSession.builder.appName("KavsakAnalizi").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    raw = (spark.readStream.format("kafka")
           .option("kafka.bootstrap.servers", servers)
           .option("subscribe", source)
           .option("startingOffsets", "earliest").load())

    def publish(batch, batch_id):
        ordered = batch.coalesce(1).sortWithinPartitions("timestamp_ms", "junction", "sim_time")
        events = ordered.select(
            F.concat_ws(":", "run_id", "junction").alias("key"),
            F.to_json(F.struct(*batch.columns)).alias("value"),
        )
        (events.write.format("kafka")
         .option("kafka.bootstrap.servers", servers)
         .option("topic", target).save())

    query = (metrics(raw, seconds).writeStream
             .outputMode("update")
             .option("checkpointLocation", os.getenv("CHECKPOINT_DIR", "/tmp/traffic-checkpoint"))
             .foreachBatch(publish)
             .start())
    query.awaitTermination()


if __name__ == "__main__":
    main()
