"""Paired common-window comparison and post-hoc cost sensitivity, no retraining."""

import numpy as np
import pandas as pd

from five_test import OUT, RULES, calendar, select
from report import interval


def run():
    cal = calendar()
    rows = []
    for n in [15, 5]:
        for key in ["rolling", "fixed"]:
            p = pd.read_parquet(OUT / f"pred{n}_{key}.parquet")
            assert (p.date >= p.fit_before).all() and (p.next_day > p.date).all()
            old = pd.read_csv(f"research/five_daily_{n}.csv", parse_dates=["date"])
            for scope in ["all", "common"] if key == "rolling" else ["common"]:
                dates = cal[:-1][cal[1:] < "2026-06-30"]
                dates = dates[dates >= ("2023-01-01" if scope == "common" else cal[50])]
                for rule in RULES:
                    f = select(p[p.date.isin(dates)], rule).dropna(subset=["entry"])
                    s = (
                        f.y.fillna(0).groupby(f.date).sum().reindex(dates, fill_value=0)
                        / 5
                    )
                    np.testing.assert_allclose(
                        s,
                        old.loc[(old.protocol == key) & old.date.isin(dates), rule],
                        atol=1e-12,
                    )
                    lo, hi = interval(s * 10000)
                    rec = {
                        "period": n,
                        "protocol": key,
                        "scope": scope,
                        "rule": rule,
                        "days": len(s),
                        "fills": len(f),
                        "low_bp": lo,
                        "high_bp": hi,
                    }
                    for cost in [15, 25, 30]:
                        value = (f.y - (cost - 15) / 10000).fillna(0)
                        r = value.groupby(f.date).sum().reindex(dates, fill_value=0) / 5
                        rec[f"net_{cost}"] = (1 + r).prod() - 1
                    rows.append(rec)
    x = pd.DataFrame(rows)
    x.to_csv("research/five_stress.csv", index=False)
    print(x.round(4).to_string(index=False))


if __name__ == "__main__":
    run()
