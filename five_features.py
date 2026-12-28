"""Reconstruct the frozen intraday features, with inputs aligned at candle end."""

from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from factors import HIST, PRICE, SECTOR, history
from five_fetch import CODES, ROOT
from seal import FEATURES, indicators

OUT = Path("out/five")
YEARS = range(2022, 2027)


def calendar():
    d = pd.read_csv(ROOT / "calendar.csv.gz")
    return pd.DatetimeIndex(d.calendar_date[d.is_trading_day == 1])


@lru_cache
def industries():
    result = {}
    for y in YEARS:
        a = pd.read_csv(ROOT / f"industry{y}-01-01.csv.gz")
        assert a.updateDate.max() <= f"{y}-01-01"
        result[y] = dict(
            zip(a.code.str.replace(".", "", regex=False), a.industry.fillna("unknown"))
        )
    return result


def aggregate(b):
    return (
        b.groupby(b.ts.dt.ceil("15min"), as_index=True)
        .agg(
            open=("open", "first"),
            high=("high", "max"),
            low=("low", "min"),
            close=("close", "last"),
            volume=("volume", "sum"),
            amount=("amount", "sum"),
        )
        .reset_index()
    )


def features(b, d, code, period):
    b = b.copy()
    b["date"] = b.ts.dt.normalize()
    b["industry"] = b.ts.dt.year.map(
        {y: industries()[y].get(code, "unknown") for y in YEARS}
    )
    g = b.groupby("date")
    p = b.date.map(d.preclose)
    cap = np.floor(p * 110 + 0.500001) / 100
    h = g.high.cummax()
    low = g.low.cummin()
    c = b.close
    b["ret"] = c / p - 1
    b["hit"] = h >= cap
    b["pin"] = c == cap
    b["broken"] = b.hit & ~b.pin
    b["prev"] = p
    b[["ts", "industry", "ret", "pin", "broken"]].to_parquet(
        OUT / f"m{period}" / f"{code}.parquet", index=False
    )
    a = g.agg(
        hit=("hit", "last"),
        sealed=("pin", "last"),
        prev=("prev", "first"),
        open=("open", "first"),
    )
    b["slot"] = g.cumcount()
    b["gain"] = b.ret
    b["jump"] = c / b.open - 1
    b["pull"] = c / h - 1
    b["span"] = (h - low) / p
    b["gap"] = g.open.transform("first") / p - 1
    b["vol_ratio"] = b.volume / b.volume.shift().rolling(16).mean()
    b["flow"] = np.log1p(b.amount)
    b["prior"] = c.shift() / c.shift(17) - 1
    b["at_cap"] = b.pin.astype(int)
    b["body"] = (c - b.open) / b.open
    b["upper"] = (b.high - np.maximum(c, b.open)) / c
    b["lower"] = (np.minimum(c, b.open) - b.low) / c
    b["momentum5"] = c.pct_change(5)
    b["volatility20"] = c.pct_change().rolling(20).std()
    b["volume5"] = b.volume / b.volume.rolling(5).mean()
    b["corr20"] = c.rolling(20).corr(np.log1p(b.volume)).clip(-1, 1)
    b["sealed"] = (b.date.map(d.close) == cap).astype(int)
    b["entry"] = g.open.shift(-1).where(
        (g.open.shift(-1) < cap) & (g.volume.shift(-1) > 0)
    )
    b["op"] = b.date.map(d.open.shift(-1))
    b["locked"] = (
        b.op <= np.floor(b.date.map(d.preclose.shift(-1)) * 90 + 0.500001) / 100
    )
    b["next_day"] = b.date.map(d.index.to_series().shift(-1))
    b["action"] = (b.date.map(d.preclose.shift(-1)) - b.date.map(d.close)).abs() > 0.001
    b["code"] = code
    b = b.join(indicators(b))
    use = (
        (h + 1e-8 >= p * 1.08)
        & (h < cap)
        & (b.ts.dt.hour < 15)
        & (b.volume > 0)
        & (b.date.map(d.isST) == 0)
        & (b.date.map(d.tradestatus) == 1)
    )
    x = b[use].drop_duplicates("date").join(history(a), on="date")
    return x[
        [
            "code",
            "ts",
            "date",
            "next_day",
            "industry",
            "entry",
            "op",
            "locked",
            "action",
            "sealed",
            *FEATURES,
            *HIST,
            *PRICE,
        ]
    ]


def process(code):
    b = pd.concat(
        [
            pd.read_parquet(ROOT / f"sample{y}.parquet", filters=[("code", "=", code)])
            for y in YEARS
        ],
        ignore_index=True,
    )
    assert b.ts.is_unique and b.ts.is_monotonic_increasing, code
    d = pd.read_csv(
        ROOT / f"{code}_d.csv.gz", parse_dates=["date"], index_col="date"
    ).reindex(calendar())
    d["open"] = d.open.where(d.tradestatus == 1)
    bars = b.groupby(b.ts.dt.normalize()).agg(n=("ts", "size"), last=("close", "last"))
    d = d.join(bars)
    d["mismatch"] = (d["last"] - d.close).abs() > 0.001
    d["active"] = d.tradestatus == 1
    d["present"] = d.n.notna()
    d["full"] = d.n == 48
    check = d.groupby(d.index.year)[
        ["active", "present", "n", "full", "mismatch"]
    ].sum()
    check["code"] = code
    check["unknown"] = [code not in industries()[y] for y in check.index]
    for period, frame in [(15, aggregate(b)), (5, b)]:
        features(frame, d, code, period).to_parquet(
            OUT / f"x{period}" / f"{code}.parquet", index=False
        )
    check.to_csv(OUT / "checks" / f"{code}.csv")


def combine(period):
    con = duckdb.connect(config={"threads": 4, "memory_limit": "2GB"})
    con.execute(
        f"""create temp view m as select * from read_parquet('out/five/m{period}/*.parquet') where isfinite(ret)"""
    )
    x = con.sql(f"""with e as (select * from read_parquet('out/five/x{period}/*.parquet')),
    a as (select ts,avg((ret>0)::int) breadth,avg(ret) market,avg(pin::int) limit_share,
    avg(broken::int) break_share,stddev_samp(ret) dispersion from m group by ts),
    s as (select ts,industry,sum(ret) total,sum((ret>0)::int) up,count(*)-1 sector_n from m
    semi join e using(ts,industry) group by ts,industry)
    select e.*,a.* exclude(ts),sector_n, gain-(total-gain)/sector_n sector_edge,
    (up-(gain>0)::int)/sector_n sector_breadth from e join a using(ts) join s using(ts,industry)
    order by code,ts""").df()
    x[PRICE + SECTOR] = x[PRICE + SECTOR].replace([np.inf, -np.inf], np.nan).fillna(0)
    x = x.replace([np.inf, -np.inf], np.nan).dropna(subset=FEATURES + ["next_day"])
    x["clock"] = x.ts.dt.strftime("%H:%M")
    x["y"] = x.op / x.entry - 1 - 0.0015
    x.to_parquet(OUT / f"panel{period}.parquet", index=False)
    print(period, len(x), flush=True)
    con.close()


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    for folder in ["m15", "m5", "x15", "x5", "checks"]:
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    todo = set(CODES)
    with ProcessPoolExecutor(3) as pool:
        while todo:
            ready = [c for c in todo if (ROOT / f"{c}_d.csv.gz").exists()]
            if not ready:
                raise FileNotFoundError(f"Missing daily files: {sorted(todo)}")
            list(pool.map(process, ready))
            todo.difference_update(ready)
            print("remaining", len(todo), flush=True)
    for n in [15, 5]:
        combine(n)
