import random
import xml.etree.ElementTree as ET


def generate(path, routes, config, scenario, seed, duration):
    randomizer = random.Random(seed)
    demand = config["demand_vph_per_lane"]
    begin, end = config["peak_fraction"]
    root = ET.Element("routes")
    for name, (edges, lanes) in routes.items():
        ET.SubElement(root, "route", id=name, edges=edges)
    for second in range(duration):
        peak = begin * duration <= second < end * duration
        rates = demand[scenario if peak else "normal"]
        for name, (_, lanes) in routes.items():
            rate = rates["avenue" if name == "avenue" else "cross"]
            for lane in range(lanes):
                if randomizer.random() < rate / 3600:
                    ET.SubElement(root, "vehicle", id=f"{name}.{second}.{lane}",
                                  depart=str(second), route=name, departLane=str(lane), departSpeed="max")
    ET.ElementTree(root).write(path, encoding="utf-8")
