import xml.etree.ElementTree as ET
from statistics import mean


def summarize(path):
    trips = ET.parse(path).findall("tripinfo")
    if not trips:
        raise ValueError("Tamamlanan yolculuk yok. DURATION değerini artırın.")
    return {
        "waiting": mean(float(t.get("waitingTime")) for t in trips),
        "travel_time": mean(float(t.get("duration")) for t in trips),
        "throughput": len(trips),
        "speed": mean(float(t.get("routeLength")) / float(t.get("duration")) for t in trips),
        "stops": mean(int(t.get("waitingCount")) for t in trips),
    }


def summary_row(run, duration, folder, count, queue, delays, elapsed, junction_count):
    return {
        **run, "duration": duration, **summarize(folder / "completed.xml"),
        "queue": queue / count, "changes": len(delays),
        "latency_ms": mean(delays) if delays else "",
        "records_per_second": count / elapsed, "continuity": count / (duration * junction_count)
    }
