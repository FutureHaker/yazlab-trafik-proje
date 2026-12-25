import json
import math
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


def configuration():
    default = Path(__file__).with_name("corridor.json")
    return json.loads(Path(os.getenv("NETWORK_CONFIG", default)).read_text(encoding="utf-8"))


def binary(name):
    home = os.getenv("SUMO_HOME")
    if home:
        exe = Path(home, "bin", name + (".exe" if os.name == "nt" else ""))
        if exe.exists():
            return str(exe)
    return name


def coordinates(signals):
    origin = signals[-1]
    scale = math.cos(math.radians(origin["lat"]))
    return [complex((s["lon"] - origin["lon"]) * scale, s["lat"] - origin["lat"]) * 111195
            for s in signals]


def build(folder, config):
    signals = config["signals"]
    points = coordinates(signals)
    north = (points[0] - points[-1]) / abs(points[0] - points[-1])
    extension = north * config["boundary_m"]
    nodes, edges, links = ET.Element("nodes"), ET.Element("edges"), ET.Element("connections")
    routes = {}

    def node(name, point, kind="priority"):
        ET.SubElement(nodes, "node", id=name, x=f"{point.real:.3f}", y=f"{point.imag:.3f}", type=kind)

    def route(name, chain, lanes):
        ids = []
        for start, end in zip(chain, chain[1:]):
            edge = f"{name}_{start}_{end}"
            ET.SubElement(edges, "edge", {"id": edge, "from": start, "to": end,
                          "numLanes": str(lanes), "speed": str(config["speed_ms"])})
            if ids:
                for i in range(lanes):
                    ET.SubElement(links, "connection", {"from": ids[-1], "to": edge,
                                  "fromLane": str(i), "toLane": str(i)})
            ids.append(edge)
        routes[name] = (" ".join(ids), lanes)

    node("N", points[0] + extension)
    node("S", points[-1] - extension)
    for signal, point in zip(signals, points):
        j = signal["id"]
        node(j, point, "traffic_light")
        node(j + "E", point - 1j * extension)
        node(j + "W", point + 1j * extension)
        if signal["east"]:
            route(j + "east", [j + "W", j, j + "E"], signal["east"])
        if signal["west"]:
            route(j + "west", [j + "E", j, j + "W"], signal["west"])
    route("avenue", ["N", *(s["id"] for s in signals), "S"], config["avenue_lanes"])
    for kind, element in (("nod", nodes), ("edg", edges), ("con", links)):
        ET.ElementTree(element).write(folder / f"road.{kind}.xml")
    subprocess.run([binary("netconvert"), "-n", "road.nod.xml", "-e", "road.edg.xml",
                    "-x", "road.con.xml", "--no-turnarounds", "-o", "road.net.xml"],
                   cwd=folder, check=True)
    network = ET.parse(folder / "road.net.xml")
    for first in network.findall("tlLogic"):
        junction = first.get("id")
        controlled = network.findall(f"connection[@tl='{junction}']")
        controlled.sort(key=lambda c: int(c.get("linkIndex")))
        main = [c.get("from").startswith("avenue_") for c in controlled]
        assert sum(main) == config["avenue_lanes"] and not all(main)
        index = list(network.getroot()).index(first)
        network.getroot().remove(first)
        for i, (name, greens) in enumerate(config["green_s"].items()):
            logic = ET.Element("tlLogic", id=junction, type="static", programID=name, offset="0")
            for direction, green in zip((True, False), greens):
                state = "".join("G" if value == direction else "r" for value in main)
                ET.SubElement(logic, "phase", state=state, duration=str(green))
                ET.SubElement(logic, "phase", state=state.replace("G", "y"), duration=str(config["yellow_s"]))
            network.getroot().insert(index + i, logic)
    network.write(folder / "road.net.xml", encoding="utf-8")
    return routes
