"""Traffic probe run: ambulance travel times from emergency scenes to candidate EDs
on calibrated background traffic, with or without signal pre-emption (SUMO + TraCI).

For every call, one ambulance is sent from the scene to each candidate ED
(common random numbers: all variants share the same background traffic).
Pre-emption: when an ambulance is within PREEMPT_DIST of its next signal, that
signal gives green to all links from the ambulance's approach edge and red to the
rest, until the ambulance has crossed; the signal then resumes its programme.

Usage: python run_probe.py TRIPS CALLS_CSV OUT_PREFIX SEED PRIORITY(0/1) END
"""
import sys, os, csv
import sumo
SUMO_HOME = sumo.SUMO_HOME
os.environ["SUMO_HOME"] = SUMO_HOME
import traci

NET = os.environ.get("PROBE_NET", os.path.join(os.environ["PROJECT_DIR"], "results/network/riyadh.net.xml.gz"))
PREEMPT_DIST = 150.0   # m, detection distance before the stop line (assumption)

trips, calls_csv, out, seed, prio, end = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])

calls = []
with open(calls_csv) as f:
    for r in csv.DictReader(f):
        calls.append(r)
calls.sort(key=lambda r: float(r["t"]))

cmd = [os.path.join(SUMO_HOME, "bin", "sumo"), "-n", NET, "-r", trips, "--begin", "0", "--end", str(end),
       "--tripinfo-output", out + ".tripinfo.xml", "--statistic-output", out + ".stats.xml",
       "--time-to-teleport", "180", "--ignore-junction-blocker", "60", "--ignore-route-errors",
       "--no-warnings", "--no-step-log", "--seed", seed,
       "--device.rerouting.probability", "0.5", "--device.rerouting.period", "300",
       "--device.rerouting.adaptation-interval", "10", "--routing-algorithm", "astar"]
import sumolib
_net = sumolib.net.readNet(NET)
TLS_EDGES = {e.getID() for e in _net.getEdges() if e.getToNode().getType().startswith("traffic_light")}
traci.start(cmd)
traci.vehicletype.copy("DEFAULT_VEHTYPE", "amb")
traci.vehicletype.setVehicleClass("amb", "emergency")
traci.vehicletype.setSpeedFactor("amb", 1.2)     # ambulances on emergency run (assumption)
traci.vehicletype.setColor("amb", (255, 0, 0, 255))

pending = list(calls)
active = {}        # vid -> record
locks = {}         # tls -> (vid, programID, phase)
done = []

def release(tls):
    vid, prog, phase = locks.pop(tls)
    try:
        traci.trafficlight.setProgram(tls, prog)
        traci.trafficlight.setPhase(tls, phase)
    except traci.TraCIException:
        pass

while traci.simulation.getMinExpectedNumber() > 0 and traci.simulation.getTime() < end:
    t = traci.simulation.getTime()
    while pending and float(pending[0]["t"]) <= t:
        c = pending.pop(0)
        for ed, ed_edge in zip(c["eds"].split("|"), c["ed_edges"].split("|")):
            vid = f"amb_{c['call']}_{ed}"
            try:
                rt = traci.simulation.findRoute(c["edge"], ed_edge, vType="amb")
                if not rt.edges:
                    continue
                rid = "r_" + vid
                traci.route.add(rid, rt.edges)
                traci.vehicle.add(vid, rid, typeID="amb", depart="now", departLane="best", departSpeed="max")
                active[vid] = dict(call=c["call"], ed=ed, t_dep=t, prio=prio, n_tls=sum(1 for e in rt.edges if e in TLS_EDGES), n_pre=0)
            except traci.TraCIException:
                pass
    if int(t) % 60 == 0:           # ambulances re-route every 60 s on current travel times
        for vid in list(active):
            try:
                traci.vehicle.rerouteTraveltime(vid)
            except traci.TraCIException:
                pass
    traci.simulationStep()
    for vid in traci.simulation.getArrivedIDList():
        if vid in active:
            r = active.pop(vid); r["t_arr"] = traci.simulation.getTime(); done.append(r)
            for tls in [k for k, v in locks.items() if v[0] == vid]:
                release(tls)
    if prio:
        # release signals the ambulance has passed
        for tls in list(locks):
            vid = locks[tls][0]
            if vid not in active:
                release(tls); continue
            nxt = traci.vehicle.getNextTLS(vid)
            if not nxt or nxt[0][0] != tls:
                release(tls)
        for vid in active:
            try:
                nxt = traci.vehicle.getNextTLS(vid)
            except traci.TraCIException:
                continue
            if not nxt:
                continue
            tls, link, dist, state = nxt[0]
            if dist > PREEMPT_DIST or tls in locks:
                continue
            lanes = traci.trafficlight.getControlledLinks(tls)
            app = traci.vehicle.getRoadID(vid)
            new = []
            for lk in lanes:
                frm = lk[0][0] if lk else ""
                new.append("G" if frm and frm.rsplit("_", 1)[0] == app else "r")
            if "G" not in new:
                continue
            locks[tls] = (vid, traci.trafficlight.getProgram(tls), traci.trafficlight.getPhase(tls))
            active[vid]["n_pre"] += 1
            traci.trafficlight.setRedYellowGreenState(tls, "".join(new))
traci.close()

with open(out + ".amb.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["call", "ed", "prio", "t_dep", "t_arr", "n_tls", "n_pre"])
    w.writeheader()
    for r in done:
        w.writerow(r)
print("ambulance trips completed", len(done), "unfinished", len(active))
