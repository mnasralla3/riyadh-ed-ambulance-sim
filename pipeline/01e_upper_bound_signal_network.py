"""Upper-bound signal network: signalise every junction of the signal-dense variant that
lies within 30 m of an OpenStreetMap node tagged highway=traffic_signals and has at
least two incoming edges, but was left uncontrolled by the import. Edges are unchanged."""
import os, re, subprocess, numpy as np, sumo, sumolib, xml.etree.ElementTree as ET
from scipy.spatial import cKDTree
W = os.environ["PROJECT_DIR"]
nd = sumolib.net.readNet(f"{W}/results/network/riyadh_dense30.net.xml.gz")
sig = {}
for fn in ("riyadh_export.osm", "riyadh_export_east.osm"):
    for ev, el in ET.iterparse(f"{W}/.cache/{fn}"):
        if el.tag == "node" and any(t.get("k") == "highway" and t.get("v") == "traffic_signals" for t in el.findall("tag")):
            sig[el.get("id")] = (float(el.get("lon")), float(el.get("lat")))
        if el.tag in ("way", "relation"): el.clear()
xy = np.array([nd.convertLonLat2XY(lo, la) for lo, la in sig.values()])
dn = nd.getNodes(); d, i = cKDTree(np.array([n.getCoord() for n in dn])).query(xy)
cand = {dn[j].getID() for dist, j in zip(d, i) if dist < 30 and dn[j].getType() not in ("traffic_light", "traffic_light_right_on_red", "dead_end") and len(dn[j].getIncoming()) >= 2}
subprocess.run([os.path.join(sumo.SUMO_HOME, "bin", "netconvert"), "-s", f"{W}/results/network/riyadh_dense30.net.xml.gz",
                "--tls.set", ",".join(sorted(cand)), "--tls.default-type", "actuated",
                "-o", f"{W}/results/network/riyadh_osmsignals.net.xml.gz", "--no-warnings"], check=True)
