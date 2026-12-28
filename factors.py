"""Point-in-time factors for the frozen 8% pilot. Run after seal.py."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from seal import FEATURES, OUT

HIST = ["n_hit", "wilson", "hit_gap", "break_gap"]
MARKET = ["breadth", "market", "limit_share", "break_share", "dispersion"]
SECTOR = ["sector_edge", "sector_breadth", "sector_n"]
PRICE = ["body", "upper", "lower", "momentum5", "volatility20", "volume5", "corr20"]


def history(d):
    hit = d.hit.astype(int)
    win = hit * d.sealed
    n = hit.shift().rolling(60, min_periods=1).sum().fillna(0)
    p = win.shift().rolling(60, min_periods=1).sum() / n.clip(lower=1)
    m = n.clip(lower=1)
    z = 1.96
    w = (p + z * z / (2 * m) - z * np.sqrt((p * (1 - p) + z * z / (4 * m)) / m)) / (
        1 + z * z / m
    )
    # At signal time even today's first open is already known.
    gap = d.open / d.prev - 1
    out = pd.DataFrame({"n_hit": n, "wilson": w.where(n > 0, 0)})
    for name, flag in [("hit_gap", win), ("break_gap", hit - win)]:
        out[name] = (
            gap.where(flag.shift() == 1).rolling(60, min_periods=1).mean().fillna(0)
        )
    return out


def bars(code, sector):
    d = pd.read_csv(f"data/daily/{code}.csv", index_col="date")
    b = pd.DataFrame(json.loads(Path(f"data/sina15/{code}.json").read_text()))
    b["date"] = b.day.str[:10]
    b["clock"] = b.day.str[11:16]
    b = b[b.date.isin(d.index)].copy()
    for col in ["open", "high", "low", "close", "volume"]:
        b[col] = b[col].astype(float)
    b["code"] = code
    b["industry"] = sector
    b["prev"] = b.date.map(d.preclose)
    cap = np.floor(b.prev * 110 + 0.500001) / 100
    b["hit"] = b.groupby("date").high.cummax() >= cap
    b["sealed"] = b.close == cap
    b["ret"] = b.close / b.prev - 1
    b["pos"] = b.ret > 0
    b["broken"] = b.hit & ~b.sealed
    a = b.groupby("date").agg(
        hit=("hit", "last"),
        sealed=("sealed", "last"),
        prev=("prev", "first"),
        open=("open", "first"),
    )
    b = b.join(history(a), on="date")
    c = b.close
    b["body"] = (c - b.open) / b.open
    b["upper"] = (b.high - np.maximum(c, b.open)) / c
    b["lower"] = (np.minimum(c, b.open) - b.low) / c
    b["momentum5"] = c.pct_change(5)
    b["volatility20"] = c.pct_change().rolling(20).std()
    b["volume5"] = b.volume / b.volume.rolling(5).mean()
    b["corr20"] = c.rolling(20).corr(np.log1p(b.volume)).clip(-1, 1)
    return b[
        [
            "date",
            "clock",
            "industry",
            "code",
            "ret",
            "pos",
            "sealed",
            "broken",
            *HIST,
            *PRICE,
        ]
    ]


def build():
    tags = pd.read_csv("data/industry.csv")
    print(tags.updateDate.value_counts().head())
    assert tags.updateDate.max() <= "2026-06-30"
    lookup = dict(
        zip(
            tags.code.str.replace(".", "", regex=False), tags.industry.fillna("unknown")
        )
    )
    codes = Path("research/sample.txt").read_text().split()
    b = pd.concat([bars(c, lookup.get(c, "unknown")) for c in codes], ignore_index=True)
    print("coverage", b[b.industry != "unknown"].code.nunique())
    keys = ["date", "clock"]
    g = b.groupby(keys)
    market = g.agg(
        breadth=("pos", "mean"),
        market=("ret", "mean"),
        limit_share=("sealed", "mean"),
        break_share=("broken", "mean"),
        dispersion=("ret", "std"),
    )
    sector = b.groupby(keys + ["industry"]).agg(
        total=("ret", "sum"), up=("pos", "sum"), count=("ret", "size")
    )
    x = (
        pd.read_csv(OUT / "events.csv")
        .replace([np.inf, -np.inf], np.nan)
        .dropna(subset=FEATURES)
    )
    x = x[x.group == "8%"].merge(
        b.drop(columns=["sealed", "broken"]), on=keys + ["code"], validate="1:1"
    )
    x = x.join(market, on=keys).join(sector, on=keys + ["industry"])
    x["sector_n"] = x["count"] - 1
    x["sector_edge"] = x.ret - (x.total - x.ret) / x.sector_n
    x["sector_breadth"] = (x.up - x.pos.astype(int)) / x.sector_n
    x[PRICE + SECTOR] = x[PRICE + SECTOR].replace([np.inf, -np.inf], np.nan).fillna(0)
    x.to_csv(OUT / "factors.csv", index=False)
    market.reset_index().query("clock=='15:00'").to_csv(OUT / "regime.csv", index=False)


if __name__ == "__main__":
    build()
