"""Summarise the destination-policy experiments (results/data/rev_*.csv).
Change in mean time to treatment space (TTS) vs P1 = geometric mean of paired
per-replication ratios, minus 1, with a 95% t interval on the log scale."""
import os, numpy as np, pandas as pd
from scipy import stats
W = os.environ.get("PROJECT_DIR", ".")

def summarize(df, by=("scenario",), base="P1_nearest",
              cols=("tts", "offload", "travel", "off30", "diverted", "tts_ctas12", "walkin_wait", "crew_h_day")):
    out = []
    for key, g in df.groupby(list(by)):
        b = g[g.policy == base].set_index("rep")
        for pol, h in g.groupby("policy"):
            h = h.set_index("rep"); row = dict(zip(by, key if isinstance(key, tuple) else (key,))); row["policy"] = pol
            for c in cols: row[c] = h[c].mean()
            row["tts_sd"] = h.tts.std(ddof=1); row["n_amb"] = h.n.mean(); row["reps"] = len(h)
            if pol != base and len(b):
                cm = h.index.intersection(b.index)
                lr = np.log(h.loc[cm, "tts"] / b.loc[cm, "tts"])
                m = lr.mean(); se = lr.std(ddof=1) / np.sqrt(len(lr)); t = stats.t.ppf(0.975, len(lr) - 1)
                row.update(pct=100 * (np.exp(m) - 1), lo=100 * (np.exp(m - t * se) - 1), hi=100 * (np.exp(m + t * se) - 1))
            out.append(row)
    return pd.DataFrame(out)

if __name__ == "__main__":
    M = pd.read_csv(f"{W}/results/data/rev_main.csv")
    summarize(M).to_csv(f"{W}/results/data/rev_main_summary.csv", index=False)
    S = pd.read_csv(f"{W}/results/data/rev_sens.csv")
    S["setting"] = S.apply(lambda r: next((f"{k}={r[k]}" for k in ("boarding", "conveyance", "capture") if k in r and pd.notna(r[k])), f"acuity={r.acuity}"), axis=1)
    summarize(S, by=("setting",)).to_csv(f"{W}/results/data/rev_sens_summary.csv", index=False)
    summarize(pd.read_csv(f"{W}/results/data/rev_pubcap.csv")).to_csv(f"{W}/results/data/rev_pubcap_summary.csv", index=False)
