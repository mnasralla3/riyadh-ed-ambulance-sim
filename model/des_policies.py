"""Coupled ED-network experiment: ambulance destination policies evaluated in the
ED discrete-event model, using ambulance travel times measured in the SUMO probe
runs (peak / off-peak; with and without signal pre-emption).

Each ambulance transport draws one probe record (an emergency scene with its three
nearest EDs and the measured travel times to each) from the pool for the current
period, so travel times keep their real joint structure (common random numbers
across policies: the same transports, records and ED random streams are reused).
"""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
import simpy
import ed_model as M

PEAK_HOURS = set(range(7, 10)) | set(range(13, 15)) | set(range(16, 21))   # assumption, Riyadh commuting peaks

POLICIES = {
    "P1_nearest":            dict(prio=0, rule="nearest"),
    "P2_nearest_priority":   dict(prio=1, rule="nearest"),
    "P3_crowd":              dict(prio=0, rule="crowd"),
    "P4_crowd_priority":     dict(prio=1, rule="crowd"),
    "P5_joint_forecast":     dict(prio=1, rule="forecast"),
    # revision: constrained crowding-aware rules (CTAS I-II go to the nearest ED;
    # others may be diverted only if the estimated extra drive is <= MAX_EXTRA min)
    "P3c_crowd_capped":      dict(prio=0, rule="crowd", cap=True),
    "P4c_crowd_prio_capped": dict(prio=1, rule="crowd", cap=True),
}
MAX_EXTRA = 10.0

MEAN_HOLD_WALKIN = float(np.exp(M.LOS_MU + M.LOS_SIGMA ** 2 / 2) @ M.WALKIN_SHARE)


def mean_hold(p: M.EDParams) -> float:
    return MEAN_HOLD_WALKIN + p.admit_rate * p.boarding_mean_min


class Network:
    def __init__(self, env, params, seed, horizon):
        self.env = env
        self.eds, self.log = M.build_network(env, params, seed, horizon)
        self.enroute = {k: 0 for k in self.eds}
        self.lag = 0.0
        self.hist = {k: [] for k in self.eds}     # per-minute (beds in use, queue) snapshots
        env.process(self._sample())

    def _sample(self):
        while True:
            for k, e in self.eds.items():
                self.hist[k].append((e.beds.count, e.queue_len()))
            yield self.env.timeout(1.0)

    def state(self, ed: str):
        """(beds in use, queue) as seen by dispatch: current, or `lag` minutes old."""
        e = self.eds[ed]
        if self.lag <= 0:
            return e.beds.count, e.queue_len()
        i = int(self.env.now - self.lag)
        return self.hist[ed][i] if i >= 0 else self.hist[ed][0]

    def wait_now(self, ed: str) -> float:
        e = self.eds[ed]; c = e.p.beds; b, q = self.state(ed)
        excess = b + q + 1 - c
        return 0.0 if excess <= 0 else excess * mean_hold(e.p) / c

    def wait_forecast(self, ed: str, eta_min: float) -> float:
        """Fluid projection of the ED state at the ambulance's arrival: current
        patients, ambulances already en route, expected walk-ins during the trip,
        minus expected bed releases."""
        e = self.eds[ed]; c = e.p.beds; h = mean_hold(e.p)
        t = self.env.now
        b, q = self.state(ed); lag = self.lag
        lam = e.p.walkin_per_day / 1440.0 * M.shift_rate_multiplier(t + eta_min / 2)
        n = b + q + self.enroute[ed]                      # en-route ambulances are known to dispatch in real time
        horizon = eta_min + lag                           # project from the (possibly old) snapshot to arrival
        released = min(b, b / h * horizon)
        eta_min = horizon
        excess = n + lam * eta_min - released + 1 - c
        return 0.0 if excess <= 0 else excess * h / c


def choose(net: Network, rec: dict, rule: str, prio: int, est: str = "ff_tti",
           ctas: int = 2, cap: bool = False) -> tuple[str, float]:
    """Pick a destination. The decision uses travel-time ESTIMATES available at
    departure (est='ff_tti': free-flow time x the period's mean network delay ratio,
    as a navigation service would give); est='oracle' uses the realised probe times
    (perfect information, an upper bound). The ambulance always drives the
    realised time."""
    eds, tt = rec["eds"], rec[f"tt{prio}"]
    te = tt if est == "oracle" else rec[f"est{prio}"]
    near = int(np.argmin(rec["ff"]))
    cand = list(range(len(eds)))
    if cap:
        if ctas <= 1:                             # CTAS I-II: nearest ED
            cand = [near]
        else:
            cand = [i for i in cand if te[i] - te[near] <= MAX_EXTRA]
    if rule == "nearest":                         # nearest by free-flow time (current practice)
        k = near
    elif rule == "crowd":                         # estimated travel time + current expected wait
        k = min(cand, key=lambda i: te[i] + net.wait_now(eds[i]))
    elif rule == "forecast":                      # estimated travel time + forecast wait at arrival
        k = min(cand, key=lambda i: te[i] + net.wait_forecast(eds[i], te[i]))
    else:
        raise ValueError(rule)
    return eds[k], tt[k]


def run(params, pools: dict, policy: str, seed: int, days: int, amb_per_day: float,
        amb_ctas=np.array([0.05, 0.20, 0.55, 0.15, 0.05]), warmup_days: int = 1,
        est: str = "ff_tti", lag: float = 0.0, trace: bool = False):
    """pools: {'peak': list[rec], 'off': list[rec]}; rec has eds, ff, tt0, tt1 (minutes)."""
    pol = POLICIES[policy]
    env = simpy.Environment()
    horizon = (days + warmup_days) * 1440
    net = Network(env, params, seed, horizon)
    net.lag = lag
    rng = np.random.default_rng(10_000 + seed)    # transport stream, identical across policies
    out = []

    def transport(i, rec, ctas):
        ed, tt = choose(net, rec, pol["rule"], pol["prio"], est=est, ctas=ctas, cap=pol.get("cap", False))
        net.enroute[ed] += 1
        t_dec = env.now
        yield env.timeout(tt)
        net.enroute[ed] -= 1
        pt = net.eds[ed].admit_ambulance(i, ctas)
        out.append(dict(id=i, t_dec=t_dec, ed=ed, nearest=rec["eds"][int(np.argmin(rec["ff"]))],
                        travel=tt, ctas=ctas, pt=pt))

    def generator():
        lam_max = amb_per_day / 1440.0 * 3 * max(M.SHIFT_SHARE.values())
        i = 0
        while True:
            yield env.timeout(rng.exponential(1 / lam_max))
            if env.now > horizon:
                return
            u = rng.random(); pick = rng.random(); c = int(rng.choice(5, p=amb_ctas))
            if u <= amb_per_day / 1440.0 * M.shift_rate_multiplier(env.now) / lam_max:
                i += 1
                hour = int((env.now / 60) % 24)
                pool = pools["peak"] if hour in PEAK_HOURS else pools["off"]
                rec = pool[int(pick * len(pool))]
                env.process(transport(i, rec, c))

    env.process(generator())
    env.run(until=horizon + 1440)   # extra day so patients finish
    rows = []
    for r in out:
        pt = r.pop("pt")
        if r["t_dec"] < warmup_days * 1440 or r["t_dec"] > horizon or pt.bed_start is None:
            continue
        r["offload"] = pt.bed_start - pt.arrival
        r["ttb"] = r["travel"] + r["offload"]
        rows.append(r)
    A = pd.DataFrame(rows)
    W = pd.DataFrame([dict(ed=p.ed, wait=p.bed_start - p.arrival, ctas=p.ctas) for p in net.log
                      if not p.ambulance and warmup_days * 1440 <= p.arrival <= horizon])
    if trace:   # hourly occupancy of each ED (warm-up check)
        T = pd.DataFrame({k: [b / net.eds[k].p.beds for b, _ in h[::60]] for k, h in net.hist.items()})
        T.index.name = "hour"
        return A, W, T
    return A, W
