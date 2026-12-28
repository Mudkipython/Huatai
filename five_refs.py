"""Reconstruct omitted daily fields using the same pinned public snapshot."""

import duckdb
import numpy as np
import pandas as pd

from five_fetch import CODES, ROOT


def build():
    from pathlib import Path

    archived = set(Path("research/five_archive.txt").read_text().split())
    codes = pd.DataFrame({"stock_code": [c[2:] for c in CODES], "code": CODES})
    con = duckdb.connect(config={"threads": 4, "memory_limit": "2GB"})
    con.register("codes", codes)
    a = con.sql("""with base as (select code,stock_code,date,round(close::double,2) as close,
    round(open::double,2) as open,volume from 'data/five/ref.parquet' join codes using(stock_code)
    where date>='2021-01-01'), f as (select * from 'data/five/adj_factor.parquet')
    select code,b.date,b.close,b.open,b.volume,v.is_st as isST,coalesce(f.back_factor,1) as factor
    from base b asof left join f on b.stock_code=f.stock_code and b.date>=f.ex_date
    left join 'data/five/valuation.parquet' v on b.stock_code=v.stock_code and b.date=v.date
    order by code,b.date""").df()
    assert not a.duplicated(["code", "date"]).any()
    a["preclose"] = (
        np.floor(
            100 * (a.close * a.factor).groupby(a.code).shift() / a.factor + 0.500001
        )
        / 100
    )
    a["tradestatus"] = (a.volume > 0).astype(int)
    a["isST"] = a.isST.astype(float)
    diffs = []
    missing = []
    for code, d in a[a.date.dt.year >= 2022].groupby("code"):
        path = ROOT / f"{code}_d.csv.gz"
        if path.exists() and code not in archived:
            b = pd.read_csv(path, parse_dates=["date"])
            m = d.merge(b, on="date", suffixes=("_a", "_b"))
            m = m[m.tradestatus_b == 1]
            diffs.append(
                pd.DataFrame(
                    {
                        k: (m[k + "_a"] - m[k + "_b"]).abs() > 0.001
                        for k in ["preclose", "open", "close", "isST"]
                    }
                )
            )
        else:
            missing.append(code)
            tmp = path.with_suffix(".tmp")
            d.to_csv(tmp, index=False, compression="gzip")
            tmp.replace(path)
    audit = pd.concat(diffs)
    print(len(audit), audit.sum(), len(missing), a.isST.isna().sum())
    if missing:
        print("archive", len(missing))
        assert set(missing) == archived
        audit.sum().rename("mismatch").to_frame().assign(compared=len(audit)).to_csv(
            "research/five_refs.csv"
        )


if __name__ == "__main__":
    build()
