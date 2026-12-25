import time
from contextlib import contextmanager
from statistics import mean

import traci
from traci import constants as tc

from sim.network import binary


def now_ms():
    return time.time_ns() // 1_000_000


@contextmanager
def simulation(folder, seed):
    traci.start([binary("sumo"), "-n", str(folder / "road.net.xml"),
                 "-r", str(folder / "trips.rou.xml"), "--seed", str(seed),
                 "--tripinfo-output", str(folder / "completed.xml"),
                 "--no-step-log", "--no-warnings", "--time-to-teleport", "-1"])
    try:
        lanes = {}
        for j in traci.trafficlight.getIDList():
            traci.trafficlight.setProgram(j, "normal")
            traci.trafficlight.setPhase(j, 0)
            traci.trafficlight.subscribe(j, [tc.TL_CURRENT_PROGRAM])
            lanes[j] = sorted(set(traci.trafficlight.getControlledLanes(j)))
            for lane in lanes[j]:
                traci.lane.subscribe(lane, [tc.LAST_STEP_VEHICLE_NUMBER, tc.LAST_STEP_MEAN_SPEED,
                                            tc.LAST_STEP_VEHICLE_HALTING_NUMBER,
                                            tc.LAST_STEP_OCCUPANCY, tc.VAR_WAITING_TIME])
        yield lanes
    finally:
        traci.close()


def sample(lanes, run, second):
    traci.simulationStep()
    timestamp = now_ms()
    values = traci.lane.getAllSubscriptionResults()
    for junction, incoming in lanes.items():
        data = [values[lane] for lane in incoming]
        count = sum(r[tc.LAST_STEP_VEHICLE_NUMBER] for r in data)
        queue = sum(r[tc.LAST_STEP_VEHICLE_HALTING_NUMBER] for r in data)
        main = sum(values[lane][tc.LAST_STEP_VEHICLE_HALTING_NUMBER]
                   for lane in incoming if lane.startswith("avenue_"))
        speed_sum = sum(r[tc.LAST_STEP_VEHICLE_NUMBER] * r[tc.LAST_STEP_MEAN_SPEED] for r in data)
        yield {
            **run, "sim_time": second, "timestamp_ms": timestamp, "junction": junction,
            "vehicles": count, "queue": queue, "main_queue": main, "side_queue": queue - main,
            "speed": speed_sum / max(1, count),
            "occupancy": mean(r[tc.LAST_STEP_OCCUPANCY] for r in data),
            "waiting": sum(r[tc.VAR_WAITING_TIME] for r in data) / max(1, count),
            "plan": traci.trafficlight.getSubscriptionResults(junction)[tc.TL_CURRENT_PROGRAM]
        }


def apply(command, run, lanes, last, second):
    if run["mode"] != "adaptive" or command["run_id"] != run["run_id"]:
        return None
    j, plan, t = command["junction"], command["plan"], command["sim_time"]
    if j not in lanes or plan not in ("normal", "priority", "cross") or not last.get(j, 0) < t <= second:
        return None
    last[j] = t
    light = traci.trafficlight
    if light.getProgram(j) == plan:
        return None
    phase, elapsed = light.getPhase(j), light.getSpentDuration(j)
    light.setProgram(j, plan)
    light.setPhase(j, phase)
    light.setPhaseDuration(j, max(1, light.getPhaseDuration(j) - elapsed))
    return {**command, "applied_ms": now_ms(), "applied_time": second}
