FROM apache/spark:3.5.5-scala2.12-java17-python3-ubuntu
WORKDIR /opt/spark/work-dir
USER root
RUN echo 'print("Kafka connector ready")' > /tmp/check.py && \
    /opt/spark/bin/spark-submit --conf spark.jars.ivy=/tmp/ivy \
    --repositories https://repo.maven.apache.org/maven2 \
    --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.5 /tmp/check.py && \
    cp /tmp/ivy/jars/*.jar /opt/spark/jars/
USER 185
COPY stream/analysis.py stream/test_analysis.py ./
ENTRYPOINT ["/opt/spark/bin/spark-submit", "--master", "local[2]", "--conf", "spark.sql.shuffle.partitions=2", "--conf", "spark.ui.enabled=false", "analysis.py"]

