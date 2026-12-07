"""Run peak background traffic to time T and dump every vehicle's position and every
signal's current state (for the SUMO network-view figure)."""
import os, sys, csv, sumo
os.environ["SUMO_HOME"] = sumo.SUMO_HOME
import traci
W = os.environ["PROJECT_DIR"]; S = W + "/.cache/sim"; O = W + "/.cache/snap"
T = float(sys.argv[1]) if len(sys.argv) > 1 else 1500
net = W + "/results/network/riyadh.net.xml.gz"
traci.start([os.path.join(sumo.SUMO_HOME, "bin", "sumo"), "-n", net, "-r", f"{S}/peak_s1.trips.xml", "--begin", "0",
             "--time-to-teleport", "180", "--ignore-junction-blocker", "60", "--ignore-route-errors", "--no-warnings",
             "--no-step-log", "--seed", "21", "--device.rerouting.probability", "0.5", "--device.rerouting.period", "300",
             "--routing-algorithm", "astar"])
while traci.simulation.getTime() < T:
    traci.simulationStep()
with open(f"{O}/vehicles.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["id", "x", "y", "angle", "speed"])
    for v in traci.vehicle.getIDList():
        x, y = traci.vehicle.getPosition(v); w.writerow([v, x, y, traci.vehicle.getAngle(v), traci.vehicle.getSpeed(v)])
with open(f"{O}/tls.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["tls", "state"])
    for t in traci.trafficlight.getIDList():
        w.writerow([t, traci.trafficlight.getRedYellowGreenState(t)])
traci.close(); print("done", T)
