"""Fixed-length rolling forecasts. No OHLC after the signal in the feature sets."""

import functools
import operator

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from scipy.linalg import solve
from sklearn.preprocessing import StandardScaler

from board_stage import ROOT
from board_stage import dates_index as calendar
from five_test import PARAM

CAL = calendar()


def panel(t):
    x = pd.concat(
        [pd.read_parquet(ROOT / f"p{t}_{y}.parquet") for y in range(2022, 2027)],
        ignore_index=True,
    )
    for k in ["dt", "next_day"]:
        x[k] = pd.to_datetime(x[k])
    assert not x.duplicated(["code", "dt"]).any() and (x.next_day > x.dt).all()
    sets = {}
    for k in [5, 15, 30, 60]:
        if f"open{k}" not in x:
            continue
        cols = ["gain"]
        for name, val in {
            "body": x.lastpx / x[f"open{k}"] - 1,
            "span": (x[f"hi{k}"] - x[f"lo{k}"]) / x.prev,
            "pull": x.lastpx / x[f"hi{k}"] - 1,
            "flow": np.log1p(x[f"amount{k}"]),
            "rv": x[f"rv{k}"],
        }.items():
            cols.append(name + str(k))
            x[cols[-1]] = val
        sets[str(k)] = cols
    x["gap"] = x.dayopen / x.prev - 1
    x["pull"] = x.lastpx / x.dayhigh - 1
    x["touch"] = (x.dayhigh == x.cap).astype(int)
    x["vwap"] = x.lastpx * x.dayvol / x.turnover - 1
    x["ratio"] = x.dayvol / x.adv
    x["first"] = x.firstclose / x.dayopen - 1
    sets["multi"] = list(
        dict.fromkeys(functools.reduce(operator.iadd, sets.values(), []))
    ) + [
        "first",
        "gap",
        "pull",
        "touch",
        "vwap",
        "ratio",
        "mom",
        "market",
        "breadth",
        "pinned",
    ]
    x["seal"] = (x.final == x.cap).astype(int)
    x["net"] = x.exit_px / x.entry - 1 - 0.0015
    x[sets["multi"]] = x[sets["multi"]].replace([np.inf, -np.inf], np.nan).fillna(0)
    return x.sort_values(["dt", "code"]).reset_index(drop=True), sets


def fit(a, b, sets, window, t, save=False):
    for name in sets:
        cols = sets[name]
        model = LGBMClassifier(**PARAM).fit(a[cols], a.seal)
        b["seal_" + name] = model.predict_proba(b[cols])[:, 1]
        if save:
            model.booster_.save_model(str(ROOT / f"{t}_{window}_seal_{name}.txt"))
    v = a.dropna(subset=["net"])
    cols = sets["multi"]
    scale = StandardScaler().fit(v[cols])
    z = scale.transform(v[cols])
    y = v.net.to_numpy()
    gram = np.einsum("ij,ik->jk", z, z) + 100 * np.eye(len(cols))
    coef = solve(gram, np.einsum("ij,i->j", z, y - y.mean()), assume_a="pos")
    b["ridge"] = np.einsum("ij,j->i", scale.transform(b[cols]), coef) + y.mean()
    assert np.isfinite(b.ridge).all()
    model = LGBMRegressor(**PARAM).fit(v[cols], v.net)
    b["return_tree"] = model.predict(b[cols])
    if save:
        model.booster_.save_model(str(ROOT / f"{t}_{window}_return.txt"))
    b["gain_rank"] = b.gain
    return b


def run(t, window):
    x, sets = panel(t)
    blocks = []
    audit = []
    # Common start for both windows, 2024+ after two full trading years.
    for i in range(505, len(CAL) - 1, 20):
        dates = CAL[i : min(i + 20, len(CAL) - 1)]
        a = x[(x.dt >= CAL[i - window - 1]) & (x.next_day < dates[0])]
        b = x[x.dt.isin(dates)].copy()
        assert a.next_day.max() < dates[0] and a.dt.nunique() <= window
        audit.append(
            [
                t,
                window,
                a.dt.min(),
                a.next_day.max(),
                dates[0],
                dates[-1],
                len(a),
                len(b),
            ]
        )
        blocks.append(fit(a, b, sets, window, t))
    p = pd.concat(blocks, ignore_index=True)
    p.to_parquet(ROOT / f"pred{t}_{window}.parquet")
    a = x[(x.dt >= CAL[-window - 1]) & (x.next_day <= CAL[-1])]
    fit(a, x.tail(1).copy(), sets, window, t, True)
    print(t, window, len(p), len(a), flush=True)
    return audit


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(3) as pool:
        tasks = [pool.submit(run, t, w) for t in (585, 600, 870) for w in (252, 504)]
        audits = functools.reduce(operator.iadd, [r.result() for r in tasks], [])
    pd.DataFrame(
        audits,
        columns=[
            "minute",
            "window",
            "start_train",
            "last_exit",
            "start_test",
            "end_test",
            "ntrain",
            "ntest",
        ],
    ).to_csv("research/board_folds.csv", index=False)
