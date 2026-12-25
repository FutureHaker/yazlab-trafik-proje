FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir kafka-python==2.2.15
COPY dashboard /app/dashboard
USER 10001
EXPOSE 8080
CMD ["python", "-m", "dashboard"]
