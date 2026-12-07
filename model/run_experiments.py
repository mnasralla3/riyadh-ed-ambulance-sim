"""Build probe pools from the SUMO runs, set up the ED scenarios and run the
destination-policy experiments. Writes results/data/exp_*.csv.

Usage: python run_experiments.py [REPS] [DAYS]
"""
import os, sys, math
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
W = os.environ["PROJECT_DIR"]; S = W + "/.cache/sim"
sys.path.insert(0, W + "/results/code")
import ed_model as M, des_policies as D

REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
DAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 7

# ---------------------------------------------------------------- probe pools
def pool(tags):
    recs = []
    for tag in tags:
        C = pd.read_csv(f"{S}/calls_{tag}.csv").set_index("call")
        tt = {}
        for p in (0, 1):
            a = pd.read_csv(f"{S}/{tag}_p{p}.amb.csv")
            a["min"] = (a.t_arr - a.t_dep) / 60.0
            tt[p] = a.set_index(["call", "ed"])["min"]
        for call, r in C.iterrows():
            eds = r.eds.split("|"); ff = np.array([float(x) for x in r.ff_min.split("|")])
            try:
                t0 = np.array([tt[0][(call, e)] for e in eds]); t1 = np.array([tt[1][(call, e)] for e in eds])
            except KeyError:
                continue
            recs.append(dict(eds=eds, ff=ff, tt0=t0, tt1=t1, call=call, tag=tag))
    return recs

PEAK = pool(["peak_s1", "peak_s2"]); OFF = pool(["off_s1", "off_s2"])
# Departure-time travel-time estimate (revision, R1.1): free-flow time x the period's
# mean delay ratio for that signal condition, i.e. what a navigation service that knows
# typical congestion, but not the trip's own realised time, would predict.
RATIO = {}
for name, P in (("peak", PEAK), ("off", OFF)):
    ff = np.concatenate([r["ff"] for r in P])
    for pr in (0, 1):
        RATIO[(name, pr)] = float(np.concatenate([r[f"tt{pr}"] for r in P]).sum() / ff.sum())
        for r in P:
            r[f"est{pr}"] = r["ff"] * RATIO[(name, pr)]
POOLS = {"peak": PEAK, "off": OFF}

# ---------------------------------------------------------------- ED scenarios
CODES = pd.read_csv(W + "/results/data/ed_codes.csv", index_col=0)["code"]
CAT = pd.read_csv(W + "/results/data/catchment_pop_moh_kamc.csv", index_col=0)["pop"]
MOH_RATE = (2110714 + 376773) / 8591748 / 365.0          # MoH ED encounters per resident per day, Riyadh 2023
KAMC_DAILY = 464.0                                          # MNGHA 2025 mean daily ED visits
AMB_CTAS = np.array([0.05, 0.20, 0.55, 0.15, 0.05])

PUBLISHED_SPACES = {"KAMC": 63, "PMBA": 36}   # resuscitation + acute care units (MNGHA web page); PMBA opening report (MoH 2013, lower of two figures)

def ed_setup(rho, capture=0.5, conveyance=0.6, boarding=120.0, pubcap=False):
    amb_day = 4.98e6 * 22.1 / 1000 / 365 * conveyance
    # ambulance load by nearest ED (current practice), from the probe pools
    near = pd.Series([r["eds"][int(np.argmin(r["ff"]))] for r in PEAK + OFF]).value_counts(normalize=True)
    params = []
    for name, code in CODES.items():
        walk = KAMC_DAILY if code == "KAMC" else MOH_RATE * CAT[name] * capture
        amb = amb_day * near.get(code, 0.0)
        p = M.EDParams(code, 1, walk, boarding_mean_min=boarding)
        h_w = D.mean_hold(p)
        h_a = float(np.exp(M.LOS_MU + M.LOS_SIGMA ** 2 / 2) @ AMB_CTAS) + p.admit_rate * boarding
        load = (walk * h_w + amb * h_a) / 1440.0
        r = rho[code] if isinstance(rho, dict) else rho
        p.beds = max(2, math.ceil(load / r))
        if pubcap and code in PUBLISHED_SPACES:
            p.beds = PUBLISHED_SPACES[code]
        params.append(p)
    return params, amb_day

TOP3 = [CODES[n] for n in CAT.sort_values(ascending=False).index[:3]]
SCEN = {
    "S1_balanced_085": 0.85,
    "S2_balanced_092": 0.92,
    "S3_unbalanced": {c: (0.95 if c in TOP3 else 0.80) for c in CODES.values},
}

ACUITY = {"base": AMB_CTAS, "lower": np.array([0.02, 0.10, 0.45, 0.30, 0.13]),
          "higher": np.array([0.10, 0.30, 0.50, 0.08, 0.02])}

def one(job):
    scen, pol, rep, kw = job
    kw = dict(kw); run_kw = {k: kw.pop(k) for k in ("est", "lag") if k in kw}
    acu = kw.pop("acuity", "base")
    params, amb_day = ed_setup(SCEN[scen], **kw)
    A, Wk = D.run(params, POOLS, pol, seed=rep, days=DAYS, amb_per_day=amb_day, amb_ctas=ACUITY[acu], **run_kw)
    hi = A[A.ctas <= 1]
    return dict(scenario=scen, policy=pol, rep=rep, acuity=acu, **kw, **run_kw,
                n=len(A), tts=A.ttb.mean(), tts_p90=A.ttb.quantile(0.9), travel=A.travel.mean(),
                offload=A.offload.mean(), off30=(A.offload > 30).mean(), diverted=(A.ed != A.nearest).mean(),
                tts_ctas12=hi.ttb.mean(), walkin_wait=Wk.wait.mean(),
                crew_h_day=A.offload.sum() / 60.0 / DAYS,        # ambulance crew-hours lost to offload per day
                )

if __name__ == "__main__":
    block = sys.argv[3] if len(sys.argv) > 3 else "main"
    print("probe records: peak", len(PEAK), "off-peak", len(OFF), "delay ratios", {k: round(v, 3) for k, v in RATIO.items()})
    for sc in SCEN:
        ps, a = ed_setup(SCEN[sc]); print(sc, {p.name: (round(p.walkin_per_day), p.beds) for p in ps}, "amb/day", round(a, 1))
    R2 = max(5, REPS // 2)
    if block == "main":
        jobs = [(sc, p, r, {}) for sc in SCEN for p in D.POLICIES for r in range(REPS)]
    elif block == "sens":
        jobs = []
        for kw in ({"boarding": 60.0}, {"boarding": 240.0}, {"conveyance": 0.4}, {"conveyance": 0.8},
                   {"capture": 0.25}, {"capture": 1.0}, {"acuity": "lower"}, {"acuity": "higher"}):
            jobs += [("S3_unbalanced", p, r, kw) for p in ["P1_nearest", "P2_nearest_priority", "P3_crowd", "P4_crowd_priority"] for r in range(R2)]
    elif block == "info":      # information quality: perfect travel times; stale ED state
        jobs = [(sc, p, r, kw) for sc in ("S2_balanced_092", "S3_unbalanced")
                for p, kw in [("P3_crowd", {"est": "oracle"}), ("P3_crowd", {"lag": 15.0}), ("P3_crowd", {"lag": 30.0}),
                              ("P5_joint_forecast", {"lag": 15.0}), ("P5_joint_forecast", {"lag": 30.0})]
                for r in range(REPS)]
    elif block == "pubcap":    # published ED space counts where available (R2.3)
        jobs = [(sc, p, r, {"pubcap": True}) for sc in ("S2_balanced_092", "S3_unbalanced")
                for p in ["P1_nearest", "P2_nearest_priority", "P3_crowd", "P4_crowd_priority", "P3c_crowd_capped"] for r in range(REPS)]
    out = W + f"/results/data/rev_{block}.csv"
    with ProcessPoolExecutor(2) as ex:
        res = list(ex.map(one, jobs, chunksize=2))
    pd.DataFrame(res).to_csv(out, index=False)
    print(block, "done", len(res), "->", out)
