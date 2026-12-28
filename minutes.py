"""15-minute pilot. Selection and execution are separate stages."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

from daily import DAILY
from sina import ROOT

OUT = Path("out/minutes")
BASE = ["gain", "peak", "pullback", "range", "touched", "turn", "relative_vol"]
TECH = [
    "K",
    "D",
    "J",
    "boll_z",
    "bandwidth",
    "rsi",
    "obv_flow",
    "wr",
    "atr",
    "vwap_gap",
    "macd",
    "hist",
]
COST = 0.0015
GROUPS = {
    "KDJ": ["K", "D", "J"],
    "BOLL": ["boll_z", "bandwidth"],
    "RSI": ["rsi"],
    "OBV": ["obv_flow"],
    "WR": ["wr"],
    "ATR": ["atr"],
    "VWAP": ["vwap_gap"],
    "MACD": ["macd", "hist"],
}
MODELS = {"base": BASE, "tech": BASE + TECH}
for key, group in GROUPS.items():
    MODELS["without_" + key] = BASE + [x for x in TECH if x not in group]


def indicators(b):
    c, h, l, v = b.close, b.high, b.low, b.volume

    def position(n):
        floor = l.rolling(n).min()
        return ((c - floor) / (h.rolling(n).max() - floor)).fillna(0.5)

    def smooth(s, n):
        return s.ewm(alpha=1 / n, adjust=False).mean()

    k = smooth(position(9) * 100, 3)
    d = smooth(k, 3)
    mid = c.rolling(20).mean()
    sd = c.rolling(20).std(ddof=0)
    diff = c.diff()
    rsi = smooth(diff.clip(lower=0), 14) / smooth(diff.abs(), 14)
    flow = (np.sign(diff) * v).rolling(20).sum() / v.rolling(20).sum()
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(
        axis=1
    )
    vw = b.amount.groupby(b.date).cumsum() / v.groupby(b.date).cumsum()
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    return pd.DataFrame(
        {
            "K": k,
            "D": d,
            "J": 3 * k - 2 * d,
            "boll_z": ((c - mid) / sd).fillna(0),
            "bandwidth": 4 * sd / mid,
            "rsi": rsi.fillna(0.5) * 100,
            "obv_flow": flow,
            "wr": 100 * (1 - position(14)),
            "atr": smooth(tr, 14) / c,
            "vwap_gap": c / vw - 1,
            "macd": macd / c,
            "hist": 2 * (macd - macd.ewm(span=9, adjust=False).mean()) / c,
        }
    )


def signals(b, daily):
    morning = b[b.clock <= "11:30"]
    g = morning.groupby("date")
    a = g.agg(
        last=("close", "last"),
        hi=("high", "max"),
        lo=("low", "min"),
        vol=("volume", "sum"),
        count=("clock", "size"),
        end=("clock", "last"),
    )
    # Float shares proxy from the previous day only.
    a["turn"] = a.vol * (daily.turn / daily.volume).shift()
    a["relative_vol"] = a.vol / a.vol.shift().rolling(5).mean()
    p = daily.preclose.reindex(a.index)
    a["cap"] = np.floor(p * 110 + 0.5000001) / 100
    a["gain"] = a["last"] / p - 1
    a["peak"] = a.hi / p - 1
    a["pullback"] = a["last"] / a.hi - 1
    a["range"] = (a.hi - a.lo) / p
    a["touched"] = (a.hi == a.cap).astype(int)
    tech = indicators(b)
    tech.index = b.date
    a = a.join(tech[(b.clock == "11:30").values])
    eligible = ((daily.isST == 0) & (daily.tradestatus == 1)).reindex(
        a.index, fill_value=False
    )
    return a[
        eligible
        & (a["count"] == 8)
        & (a.end == "11:30")
        & (a.gain >= 0.05 - 1e-10)
        & (a["last"] < a.cap)
        & (a.hi <= a.cap)
        & (a.vol > 0)
    ]


def sample(code, calendar):
    b = pd.DataFrame(json.loads((ROOT / f"{code}.json").read_text()))
    b = b[b.day.str[:10].isin(calendar)].copy()
    if b.empty:
        return pd.DataFrame()
    b["date"], b["clock"] = b.day.str[:10], b.day.str[11:16]
    assert b.day.is_monotonic_increasing and b.day.is_unique
    cols = ["high", "low", "close", "volume", "amount"]
    b[cols] = b[cols].astype(float)
    daily = pd.read_csv(DAILY / f"{code}.csv", index_col="date").reindex(calendar)
    a = signals(b, daily)
    if a.empty:
        return pd.DataFrame()
    a["code"] = code
    a["exit_date"] = calendar.to_series().shift(-1)
    for clock, name, offset in [("13:15", "entry", 0), ("10:00", "exit", -1)]:
        snap = b[b.clock == clock].set_index("date").reindex(calendar)
        a[name] = snap.close.where(snap.volume > 0).shift(offset)
    a["unfilled"] = a.entry >= a.cap
    a["locked"] = (
        a.exit
        <= np.floor(daily.preclose.shift(-1) * 90 + 0.5000001).reindex(a.index) / 100
    )
    a["exit_clock"] = "10:00"
    for dt in a.index[a.locked]:
        day = a.at[dt, "exit_date"]
        floor = np.floor(daily.at[day, "preclose"] * 90 + 0.5000001) / 100
        later = b[
            (b.date == day) & (b.clock > "10:00") & (b.close > floor) & (b.volume > 0)
        ]
        if later.empty:
            # Keep a marked loss, explicitly flagged as non-executable.
            a.at[dt, "exit_clock"] = "mark"
        else:
            a.at[dt, "exit"] = later.close.iloc[0]
            a.at[dt, "exit_clock"] = later.clock.iloc[0]
    a["gross"] = a.exit / a.entry - 1
    a["action"] = (daily.preclose.shift(-1) - daily.close).abs().reindex(
        a.index
    ) > 0.001
    a["mismatch"] = (
        b[b.clock == "15:00"].set_index("date").close - daily.close
    ).abs().reindex(a.index) > 0.001
    a["volume_error"] = (
        (b.groupby("date").volume.sum() / daily.volume - 1).abs().reindex(a.index)
    )
    return a


def evaluate(panel, calendar):
    records, ranks = [], []
    for day in calendar[50:-1]:
        train = panel[(panel.exit_date < day) & ~panel.unfilled]
        test = panel[panel.index == day].copy().sort_values("code")
        if test.empty or len(train) < 50:
            continue
        for name, features in MODELS.items():
            model = GradientBoostingRegressor(
                n_estimators=40,
                max_depth=2,
                learning_rate=0.05,
                min_samples_leaf=10,
                random_state=42,
            )
            model.fit(train[features], train.gross)
            test[name] = model.predict(test[features])
        ranks.append(test)
        row = {"date": day, "n": len(test), "train": len(train)}
        for name in ["pool", "gain", *MODELS]:
            chosen = test if name == "pool" else test.nlargest(5, name)
            row[name] = (chosen.gross - COST).where(~chosen.unfilled, 0).mean()
            row[name + "_fills"] = int((~chosen.unfilled).sum())
        records.append(row)
    return pd.DataFrame(records).set_index("date"), pd.concat(ranks)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    codes = (ROOT / "codes.txt").read_text().split()
    available = [
        c
        for c in codes
        if (ROOT / f"{c}.json").exists() and (DAILY / f"{c}.csv").exists()
    ]
    calendar = pd.Index(
        sorted(
            {d for c in available[:10] for d in pd.read_csv(DAILY / f"{c}.csv").date}
        )
    )
    panels = [sample(c, calendar) for c in available]
    raw = pd.concat(panels).sort_index()
    raw = raw[raw.index < calendar[-1]]
    print("stocks, sessions, signals:", len(available), len(calendar), len(raw))
    print(raw[["unfilled", "locked", "action", "mismatch"]].sum())
    panel = raw.replace([np.inf, -np.inf], np.nan).dropna(
        subset=BASE + TECH + ["entry", "exit", "gross"]
    )
    print("missing prices", raw[["entry", "exit"]].isna().sum().sum())
    print("locked", panel[panel.locked][["code", "exit_clock"]])
    print("volume error >1%", (panel.volume_error > 0.01).sum())
    print(
        "complete",
        len(panel),
        "max return",
        panel.gross.max(),
        "min",
        panel.gross.min(),
    )
    raw.to_csv(OUT / "signals.csv")
    daily, ranks = evaluate(panel, calendar)
    daily.to_csv(OUT / "daily.csv")
    ranks.to_csv(OUT / "ranks.csv")
    print(
        daily.index[0], daily.index[-1], len(daily), daily.n.sum(), (daily.n > 5).sum()
    )
    for name in ["pool", "gain", "base", "tech"]:
        s = daily[name]
        nav = (1 + s).cumprod()
        print(
            name,
            daily[name + "_fills"].sum(),
            s.mean(),
            (s > 0).mean(),
            nav.iloc[-1] - 1,
            (nav / nav.cummax().clip(lower=1) - 1).min(),
        )
    for name in ["gain", "base", "pool"]:
        delta = daily.tech - daily[name]
        print("tech minus", name, delta.mean(), (delta > 0).sum(), (delta < 0).sum())
    from report import report

    report(daily, ranks, panel, raw, available, OUT, COST, GROUPS)
    print(daily.groupby(daily.index.str[:7])[["pool", "gain", "base", "tech"]].mean())


if __name__ == "__main__":
    main()
