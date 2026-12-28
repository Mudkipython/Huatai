"""Shared historical / live signal definitions."""

from pathlib import Path

import lightgbm as lgb
import numpy as np

BASE = ["gain", "gap", "pull", "span", "mom"]
FULL = BASE + [
    "ratio",
    "flow",
    "rebound",
    "touch",
    "breadth",
    "market",
    "pins",
    "broken",
    "sector",
    "strength",
    "up",
    "sectorpins",
]
TIMES = {s: 870 if s == "S2" else 600 for s in ["S1", "S2", "S3", "S4", "S5", "S6"]}
TARGETS = ["seal", "fill", "ret", "risk"]


def candidates(x, t):
    x = x.copy()
    x["gain"] = x.lastpx / x.prev - 1
    x["gap"] = x.opening / x.prev - 1
    x["pull"] = x.lastpx / x.high - 1
    x["span"] = (x.high - x.low) / x.prev
    x["rebound"] = x.lastpx / x.low - 1
    x["ratio"] = x.vol / x.adv
    x["flow"] = np.log1p(x.vol * x.lastpx)
    x["touch"] = (x.high >= x.cap).astype(int)
    x["pin"] = (x.lastpx >= x.cap).astype(int)
    x["breaks"] = x.touch - x.pin
    x["positive"] = (x.gain > 0).astype(int)
    g = x.groupby("dt")
    for f, col in zip(
        ["breadth", "market", "pins", "broken"], ["positive", "gain", "pin", "breaks"]
    ):
        x[f] = g[col].transform("mean")
    s = x.groupby(["dt", "industry"])
    x["sector"] = s.gain.transform("mean")
    x["strength"] = x.gain - x.sector
    x["up"] = s.positive.transform("mean")
    x["sectorpins"] = s.pin.transform("mean")
    x = x[(x.lastpx < x.cap) & (x.vol > 0) & x.mom.notna()].copy()
    strong = x.gain >= 0.05 - 1e-9
    if t == 870:
        x["S2"] = strong & (x.pull >= -0.02)
    else:
        x["S1"] = strong
        x["S3"] = strong & (x.touch == 1)
        x["S4"] = (x.sector >= 0.01) & (x.strength >= 0.03) & (x.up >= 0.6) & strong
        x["S5"] = (x.mom >= 0.05) & x.gain.between(-0.03, 0) & (x.ratio < 0.18)
        x["S6"] = (x.mom <= -0.08) & (x.rebound >= 0.02) & (x.gain <= 0.02)
    cols = [k for k, v in TIMES.items() if t == v]
    return x[x[cols].any(axis=1)].copy()


def score(x, models, cols):
    x = x.copy()
    for key, model in models.items():
        x["p_" + key] = model.predict(x[cols], num_threads=1)
    x["score"] = x.p_fill * (x.p_ret - 0.02 * x.p_risk + 0.002 * x.p_seal)
    return x


def load_models(folder, t):
    return {
        k: lgb.Booster(model_file=str(Path(folder) / f"{t}_{k}.txt")) for k in TARGETS
    }


def select(x, s, method):
    q = x[x[s]]
    if method == "rule":
        col = {"S4": "strength", "S5": "mom", "S6": "rebound"}.get(s, "gain")
    else:
        col = "score"
    return q.sort_values(
        ["dt", col, "code"], ascending=[True, False, True]
    ).drop_duplicates("dt")
