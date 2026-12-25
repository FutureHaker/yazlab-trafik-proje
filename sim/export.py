import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

from sim.demand import generate
from sim.network import build, configuration


def main():
    config = configuration()
    parser = argparse.ArgumentParser(description="SUMO ağını ve rotaları kaydet")
    parser.add_argument("--scenario", choices=config["demand_vph_per_lane"], default="surge")
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--duration", type=int, default=600)
    parser.add_argument("--output", type=Path, default=Path("tmp/network"))
    args = parser.parse_args()
    folder = args.output
    folder.mkdir(parents=True, exist_ok=True)
    routes = build(folder, config)
    generate(folder / "trips.rou.xml", routes, config, args.scenario, args.seed, args.duration)
    root = ET.Element("configuration")
    inputs = ET.SubElement(root, "input")
    ET.SubElement(inputs, "net-file", value="road.net.xml")
    ET.SubElement(inputs, "route-files", value="trips.rou.xml")
    ET.SubElement(ET.SubElement(root, "time"), "end", value=str(args.duration))
    ET.SubElement(ET.SubElement(root, "random_number"), "seed", value=str(args.seed))
    ET.SubElement(ET.SubElement(root, "processing"), "time-to-teleport", value="-1")
    ET.ElementTree(root).write(folder / "road.sumocfg", encoding="utf-8")


if __name__ == "__main__":
    main()
