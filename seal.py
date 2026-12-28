"""First passage events and chronological seal classification."""

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from minutes import TECH, indicators

OUT = Path("out/seal")
DATES = (
    pd.read_csv("data/daily/sh603222.csv").date.tolist()
    if __name__ == "__main__"
    else []
)
FEATURES = [
    "slot",
    "gain",
    "jump",
    "pull",
    "span",
    "gap",
    "vol_ratio",
    "flow",
    "prior",
    "at_cap",
] + TECH


def execution(group, i, cap, queue):
    later = group[i + 1 :]
    if queue:
        return cap if any(b["low"] < cap and b["volume"] > 0 for b in later) else np.nan
    if later and later[0]["volume"] > 0 and 0 < later[0]["open"] < cap:
        return later[0]["open"]
    return np.nan


def collect(code, dates):
    daily = pd.read_csv(f"data/daily/{code}.csv", index_col="date").reindex(dates)
    b = pd.DataFrame(json.loads(Path(f"data/sina15/{code}.json").read_text()))
    assert b.day.is_unique and b.day.is_monotonic_increasing
    b["date"] = b.day.str[:10]
    cols = ["open", "close", "high", "low", "amount", "volume"]
    b[cols] = b[cols].astype(float)
    b = b.join(indicators(b))
    b["vol_ratio"] = b.volume / b.volume.shift().rolling(16).mean()
    b["prior"] = b.close.shift() / b.close.shift(17) - 1
    groups = {}
    for bar in b.to_dict("records"):
        groups.setdefault(bar["date"], []).append(bar)
    rows = []
    for day, nxt in itertools.pairwise(dates):
        group = groups.get(day, [])
        if not group or daily.at[day, "isST"] != 0 or daily.at[day, "tradestatus"] != 1:
            continue
        p = daily.at[day, "preclose"]
        if not p > 0:
            continue
        cap = int(p * 110 + 0.500001) / 100
        thresholds = {f"{t}%": p * (1 + t / 100) for t in (5, 7, 8, 9)}
        thresholds["queue"] = cap
        following = groups.get(nxt, [])
        op = (
            following[0]["open"]
            if following
            and following[0]["day"][11:16] == "09:45"
            and following[0]["volume"] > 0
            else np.nan
        )
        floor = np.floor(daily.at[nxt, "preclose"] * 90 + 0.500001) / 100
        high = 0
        low = np.inf
        for i, bar in enumerate(group):
            clock = bar["day"][11:16]
            if clock >= "15:00":
                break
            high = max(high, bar["high"])
            low = min(low, bar["low"])
            if high > cap or bar["volume"] <= 0:
                continue
            for key, level in list(thresholds.items()):
                if high + 1e-8 < level:
                    continue
                del thresholds[key]
                # If the same candle already touched the limit, this is no longer a pre-limit signal.
                if key != "queue" and high >= cap:
                    continue
                entry = execution(group, i, cap, key == "queue")
                c = bar["close"]
                rows.append(
                    dict(
                        code=code,
                        date=day,
                        clock=clock,
                        group=key,
                        entry=entry,
                        op=op,
                        locked=op <= floor,
                        sealed=int(daily.at[day, "close"] == cap),
                        slot=i,
                        gain=c / p - 1,
                        jump=c / bar["open"] - 1,
                        pull=c / high - 1,
                        span=(high - low) / p,
                        gap=group[0]["open"] / p - 1,
                        flow=np.log1p(bar["amount"]),
                        at_cap=int(c == cap),
                        **{k: bar[k] for k in TECH + ["vol_ratio", "prior"]},
                    )
                )
    return rows


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    codes = Path("research/sample.txt").read_text().split()
    frame = pd.DataFrame(row for code in codes for row in collect(code, DATES))
    print(frame.groupby("group").size())
    frame.to_csv(OUT / "events.csv", index=False)
