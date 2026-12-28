from concurrent.futures import ProcessPoolExecutor

import lightgbm as lgb
import numpy as np
import pandas as pd

from paper.six import BASE, FULL, TARGETS, candidates, score
from six_data import ROOT, dates_index

CAL = dates_index()


def prepare(t):
    x = pd.concat(
        [
            candidates(pd.read_parquet(ROOT / f"b{t}_{y}.parquet"), t)
            for y in range(2022, 2027)
        ],
        ignore_index=True,
    )
    for col in ["dt", "nxt"]:
        x[col] = pd.to_datetime(x[col])
    assert not x.duplicated(["dt", "code"]).any()
    x["seal"] = (x.final == x.cap).astype(int)
    x["fill"] = ((x.buy > 0) & (x.buy < x.cap)).astype(int)
    x["ret"] = (x.sell * x.sf / x.factor / x.buy - 1 - 0.0015).where(x["fill"] == 1)
    x["risk"] = (x.ret <= -0.03).astype(float).where(x.ret.notna())
    x.sort_values(["dt", "code"]).to_parquet(ROOT / f"events{t}.parquet", index=False)
    print(t, len(x), flush=True)


def fit(a, cols):
    models = {}
    for k in TARGETS:
        v = a[a[k].notna()]
        models[k] = lgb.train(
            {
                "objective": "regression" if k == "ret" else "binary",
                "num_leaves": 7,
                "max_depth": 3,
                "learning_rate": 0.05,
                "seed": 42,
                "num_threads": 1,
                "verbosity": -1,
                "force_col_wise": True,
            },
            lgb.Dataset(v[cols], label=v[k]),
            num_boost_round=60,
        )
    return models


def run(t, w, method):
    x = pd.read_parquet(ROOT / f"events{t}.parquet")
    cols = FULL if method == "full" else BASE
    preds = []
    audit = []
    for i in range(505, len(CAL) - 1, 60):
        dates = CAL[i : min(i + 60, len(CAL) - 1)]
        a = x[(x.dt >= CAL[i - w - 1]) & (x.nxt < dates[0])]
        b = x[x.dt.isin(dates)]
        assert a.nxt.max() < dates[0] and a.dt.nunique() <= w
        audit.append([a.dt.min(), a.nxt.max(), dates[0], dates[-1], len(a), len(b)])
        preds.append(score(b, fit(a, cols), cols))
    p = pd.concat(preds)
    assert np.isfinite(p.score).all()
    p.to_parquet(ROOT / f"pred{t}_{w}_{method}.parquet", index=False)
    pd.DataFrame(
        audit,
        columns=["train_start", "label_end", "test_start", "test_end", "train", "test"],
    ).assign(t=t, w=w, method=method).to_csv(
        ROOT / f"folds{t}_{w}_{method}.csv", index=False
    )
    if method == "full" and w == 504:
        for k, m in fit(x[x.dt >= CAL[-w - 1]], cols).items():
            m.save_model(str(ROOT / f"{t}_{k}.txt"))
    print(t, w, method, len(p), flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(prepare, [600, 870]))
        jobs = [
            pool.submit(run, t, w, m)
            for w in [504, 252]
            for t in [600, 870]
            for m in ["full", "base"]
        ]
        for j in jobs:
            j.result()
    pd.concat([pd.read_csv(f) for f in sorted(ROOT.glob("folds*.csv"))]).to_csv(
        "research/six_folds.csv", index=False
    )
