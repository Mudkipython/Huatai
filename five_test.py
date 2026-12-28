"""The three locked rules at two resolutions; no hyperparameter search."""

import sys

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from factors import HIST, MARKET, PRICE, SECTOR
from five_features import OUT, calendar
from seal import FEATURES

FULL = FEATURES + HIST + MARKET + SECTOR + PRICE
PARAM = {
    "n_estimators": 60,
    "max_depth": 3,
    "learning_rate": 0.05,
    "n_jobs": 1,
    "random_state": 42,
    "num_leaves": 7,
    "verbosity": -1,
}
RULES = ["V0", "TwoStage", "Hybrid"]


def fit_block(events, dates):
    start = dates[0]
    train = events[events.date < start]
    t = events[events.date.isin(dates)].copy()
    if t.empty:
        return t
    for name, features in [("V0", FEATURES), ("V4", FULL)]:
        clf = LGBMClassifier(**PARAM).fit(train[features], train.sealed)
        t[name] = clf.predict_proba(t[features])[:, 1]
    t["TwoStage"] = 0.0
    valid = train[(train.next_day < start) & train.y.notna()].sort_values(
        ["date", "clock", "code"]
    )
    for label in [0, 1]:
        part = valid[valid.sealed == label]
        scale = StandardScaler().fit(part[FULL])
        model = Ridge(alpha=100, solver="lsqr").fit(scale.transform(part[FULL]), part.y)
        w = t.V4 if label else 1 - t.V4
        t["TwoStage"] += w * (
            np.einsum("ij,j->i", scale.transform(t[FULL]), model.coef_)
            + model.intercept_
        )
    t["fit_before"] = start
    return t


def select(p, rule):
    name = "TwoStage" if rule == "TwoStage" else "V0"
    q = p[p[name] > 0] if name == "TwoStage" else p[p[name] >= 0.5]
    q = (
        q.sort_values(
            ["date", "clock", name, "code"], ascending=[True, True, False, True]
        )
        .groupby("date")
        .head(5)
    )
    return q[q.TwoStage > 0] if rule == "Hybrid" else q


def summary(q, dates):
    f = q[q.entry.notna()]
    s = f.y.fillna(0).groupby(f.date).sum().reindex(dates, fill_value=0) / 5
    nav = (1 + s).cumprod()
    return s, {
        "days": len(s),
        "orders": len(q),
        "fills": len(f),
        "missing": f.op.isna().sum(),
        "locked": f.locked.sum(),
        "actions": f.action.sum(),
        "mean": f.y.fillna(0).mean(),
        "hit": f.sealed.mean(),
        "win": (f.y > 0).mean(),
        "net": nav.iloc[-1] - 1,
        "dd": (nav / nav.cummax().clip(lower=1) - 1).min(),
    }


def run(period):
    events = pd.read_parquet(OUT / f"panel{period}.parquet")
    assert not events.duplicated(["code", "date"]).any()
    assert np.isfinite(events[FULL]).all().all()
    cal = calendar()
    all_dates = cal[50:-1]
    independent = cal[:-1][cal[1:] < "2026-06-30"]
    metrics = []
    series = []
    for protocol in ["fixed", "rolling"]:
        dates = all_dates[all_dates.year > 2022] if protocol == "fixed" else all_dates
        step = len(dates) if protocol == "fixed" else 5
        p = pd.concat(
            [fit_block(events, dates[i : i + step]) for i in range(0, len(dates), step)]
        )
        p.to_parquet(OUT / f"pred{period}_{protocol}.parquet", index=False)
        day = pd.DataFrame(index=dates)
        day.index.name = "date"
        day["protocol"] = protocol
        day["independent"] = dates.isin(independent)
        for rule in RULES:
            q = select(p, rule)
            day[rule], _ = summary(q, dates)
            groups = {
                str(y): dates[(dates.year == y) & dates.isin(independent)]
                for y in dates.year.unique()
            }
            groups.update(
                independent=dates.intersection(independent),
                overlap=dates.difference(independent),
            )
            for key, ds in groups.items():
                _, stats = summary(q[q.date.isin(ds)], ds)
                metrics.append(
                    dict(period=period, protocol=protocol, year=key, rule=rule, **stats)
                )
        series.append(day)
        print(period, protocol, len(p), flush=True)
    pd.concat(series).to_csv(f"research/five_daily_{period}.csv")
    pd.DataFrame(metrics).to_csv(f"research/five_metrics_{period}.csv", index=False)


if __name__ == "__main__":
    run(int(sys.argv[1]))
