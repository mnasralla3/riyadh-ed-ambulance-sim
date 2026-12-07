"""Emergency department network model (discrete-event, SimPy).

Each ED is a pool of treatment spaces (beds). Patients arrive as walk-ins
(non-homogeneous Poisson, shift profile) or by ambulance (injected by the
coupled traffic simulation). A patient holds a bed for the door-to-disposition
time, drawn from a lognormal fitted by CTAS level to Saudi national data
(Alharbi et al. 2023, Front Public Health, doi:10.3389/fpubh.2023.1265707);
admitted patients then keep the bed while boarding. Higher-acuity patients
(lower CTAS number) are served first; ambulance patients waiting for a bed are
in offload delay.

All times are in minutes.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
import numpy as np
import simpy

CTAS = ["I", "II", "III", "IV", "V"]

# Alharbi et al. 2023: door-to-disposition median and IQR (min) and share of visits
LOS_MEDIAN = np.array([142, 117, 80, 50, 41], float)
LOS_Q1 = np.array([59, 50, 39, 26, 21], float)
LOS_Q3 = np.array([277, 232, 158, 96, 71], float)
WALKIN_SHARE = np.array([0.71, 4.13, 46.67, 35.12, 13.37]) / 100.0
ADMIT_RATE = 0.1443          # Alharbi et al. 2023, share admitted (all CTAS)
SHIFT_SHARE = {"night": 0.2886, "morning": 0.3312, "evening": 0.3802}  # 00-08, 08-16, 16-24

_Z = 0.6744897501960817      # standard normal 75th percentile
LOS_MU = np.log(LOS_MEDIAN)
LOS_SIGMA = (np.log(LOS_Q3) - np.log(LOS_Q1)) / (2 * _Z)


def shift_rate_multiplier(t_min: float) -> float:
    """Arrival-rate multiplier for minute-of-day t (mean over the day = 1)."""
    h = (t_min / 60.0) % 24
    if h < 8:
        s = SHIFT_SHARE["night"]
    elif h < 16:
        s = SHIFT_SHARE["morning"]
    else:
        s = SHIFT_SHARE["evening"]
    return s * 3.0  # each shift is one third of the day


@dataclass
class EDParams:
    name: str
    beds: int
    walkin_per_day: float
    boarding_mean_min: float = 120.0   # assumption; varied in sensitivity analysis
    boarding_cv: float = 1.0
    admit_rate: float = ADMIT_RATE
    ambulance_ctas_share: np.ndarray = field(
        default_factory=lambda: np.array([0.05, 0.20, 0.55, 0.15, 0.05]))  # assumption; sensitivity


@dataclass
class Patient:
    pid: int
    ed: str
    ctas: int              # 0..4 for I..V
    arrival: float
    ambulance: bool
    bed_start: float | None = None
    bed_end: float | None = None
    meta: dict = field(default_factory=dict)


class ED:
    def __init__(self, env: simpy.Environment, p: EDParams, rng: np.random.Generator, log: list):
        self.env, self.p, self.rng, self.log = env, p, rng, log
        self.beds = simpy.PriorityResource(env, capacity=p.beds)
        self._pid = 0

    # --- state seen by a dispatcher -------------------------------------------------
    def occupancy(self) -> float:
        return self.beds.count / self.p.beds

    def queue_len(self) -> int:
        return len(self.beds.queue)

    def expected_wait(self) -> float:
        """Crude expected wait for a new high-priority arrival (min): queue ahead
        divided by bed turnover rate (beds / mean bed-holding time)."""
        mean_hold = float(np.exp(LOS_MU + LOS_SIGMA ** 2 / 2) @ WALKIN_SHARE) \
            + self.p.admit_rate * self.p.boarding_mean_min
        turnover = self.p.beds / mean_hold
        ahead = self.queue_len() + max(0, self.beds.count - self.p.beds + 1)
        return ahead / turnover if turnover > 0 else math.inf

    # --- sampling ----------------------------------------------------------------------
    def _los(self, ctas: int) -> float:
        return float(np.exp(self.rng.normal(LOS_MU[ctas], LOS_SIGMA[ctas])))

    def _boarding(self) -> float:
        m, cv = self.p.boarding_mean_min, self.p.boarding_cv
        if m <= 0:
            return 0.0
        s2 = math.log(1 + cv ** 2)
        return float(np.exp(self.rng.normal(math.log(m) - s2 / 2, math.sqrt(s2))))

    # --- processes -----------------------------------------------------------------------
    def patient(self, pt: Patient):
        with self.beds.request(priority=pt.ctas) as req:
            yield req
            pt.bed_start = self.env.now
            hold = self._los(pt.ctas)
            if self.rng.random() < self.p.admit_rate:
                hold += self._boarding()
                pt.meta["admitted"] = True
            yield self.env.timeout(hold)
            pt.bed_end = self.env.now
        self.log.append(pt)

    def walkins(self, horizon: float):
        base = self.p.walkin_per_day / 1440.0
        lam_max = base * 3 * max(SHIFT_SHARE.values())
        while True:
            yield self.env.timeout(self.rng.exponential(1 / lam_max))
            if self.env.now > horizon:
                return
            if self.rng.random() <= base * shift_rate_multiplier(self.env.now) / lam_max:
                self._pid += 1
                ctas = int(self.rng.choice(5, p=WALKIN_SHARE))
                self.env.process(self.patient(Patient(self._pid, self.p.name, ctas, self.env.now, False)))

    def admit_ambulance(self, pid: int, ctas: int, meta: dict | None = None) -> Patient:
        pt = Patient(pid, self.p.name, ctas, self.env.now, True, meta=meta or {})
        self.env.process(self.patient(pt))
        return pt


def build_network(env, params: list[EDParams], seed: int, horizon: float):
    rng = np.random.default_rng(seed)
    log: list[Patient] = []
    eds = {p.name: ED(env, p, np.random.default_rng(rng.integers(1 << 32)), log) for p in params}
    for e in eds.values():
        env.process(e.walkins(horizon))
    return eds, log
