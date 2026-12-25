import argparse
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from .monitor import Monitor

PUBLIC = Path(__file__).with_name("public")
ASSETS = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


def replay(monitor, path, rate):
    monitor.status = "Tekrar"
    previous = 0
    with path.open(encoding="utf-8-sig") as source:
        for line in source:
            event = json.loads(line)
            step = event["sim_time"]
            if step > previous:
                time.sleep((step - previous) / rate)
                previous = step
            monitor.update(event)
    monitor.status = "Tekrar bitti"


def consume(monitor):
    from kafka import KafkaConsumer
    from kafka.errors import KafkaError

    while True:
        try:
            consumer = KafkaConsumer(
                os.getenv("RAW_TOPIC", "traffic.raw"), os.getenv("APPLIED_TOPIC", "traffic.applied"),
                bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092").split(","),
                auto_offset_reset="earliest", group_id=None, enable_auto_commit=False,
            )
            monitor.status = "Kafka"
            try:
                for msg in consumer:
                    try:
                        monitor.update(json.loads(msg.value))
                    except (ValueError, KeyError, TypeError) as exc:
                        print("Geçersiz kayıt:", exc, flush=True)
            finally:
                consumer.close()
        except KafkaError as exc:
            print(exc, flush=True)
            monitor.status = "Yeniden bağlanıyor"
            time.sleep(2)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path in ASSETS:
            filename, mime = ASSETS[path]
            data = (PUBLIC / filename).read_bytes()
        elif path in ("/healthz", "/api/state"):
            mime = "application/json"
            state = self.server.monitor.snapshot() if path == "/api/state" else {"ok": True}
            data = json.dumps(state, allow_nan=False).encode()
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--rate", type=float, default=1)
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if args.rate <= 0 or (args.replay and not args.replay.is_file()):
        parser.error("Tekrar dosyasını ve hızını kontrol edin.")
    monitor = Monitor(bool(args.replay))
    host = "127.0.0.1" if args.replay else "0.0.0.0"
    server = ThreadingHTTPServer((host, args.port), Handler)
    server.monitor = monitor
    worker = Thread(target=replay, args=(monitor, args.replay, args.rate)) if args.replay else Thread(target=consume, args=(monitor,))
    worker.daemon = True
    worker.start()
    print(f"http://localhost:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()

