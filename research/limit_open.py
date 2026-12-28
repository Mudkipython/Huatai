"""Paired exit diagnostics, not a queue simulator. Run from repository root."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

root = Path("out/minutes")
r = pd.read_csv(root / "ranks.csv")
events = []
opens = {}
for code in Path("research/sample.txt").read_text().split():
    bars = {}
    for b in json.loads(Path(f"data/sina15/{code}.json").read_text()):
        day, clock = b["day"].split()
        bars.setdefault(day, {})[clock[:5]] = b
    daily = pd.read_csv(f"data/daily/{code}.csv").set_index("date")
    for day, group in bars.items():
        if "09:45" in group:
            opens[code, day] = float(group["09:45"]["open"])
    for day, nxt in zip(daily.index, daily.index[1:]):
        if not "2026-09-08" <= day <= "2026-12-24":
            continue
        d = daily.loc[day]
        group = bars.get(day, {})
        if d.isST != 0 or d.tradestatus != 1 or len(group) != 16:
            continue
        cap = int(d.preclose * 110 + 0.500001) / 100
        hits = [
            t
            for t, b in group.items()
            if float(b["high"]) == cap and float(b["volume"]) > 0
        ]
        if not hits or max(float(b["high"]) for b in group.values()) > cap:
            continue
        hit = min(hits)
        # Limit order placed after the first touching bar; later trade below the cap.
        possible = any(
            t > hit and float(b["low"]) < cap and float(b["volume"]) > 0
            for t, b in group.items()
        )
        op = opens.get((code, nxt))
        ten = bars.get(nxt, {}).get("10:00")
        floor = int(daily.loc[nxt, "preclose"] * 90 + 0.500001) / 100
        events.append(
            {
                "date": day,
                "code": code,
                "hit": hit,
                "possible": possible,
                "sealed": d.close == cap,
                "entry": cap,
                "op": op,
                "ten": float(ten["close"]) if ten else None,
                "floor": floor,
            }
        )
x = pd.DataFrame(events)
x.to_csv(root / "limit_events.csv", index=False)
print(len(x), x.possible.sum(), x[["op", "ten"]].isna().sum())
x = x.dropna()
r = r[~r.unfilled].copy()
r["op"] = [opens.get((a.code, a.exit_date)) for a in r.itertuples()]
r["ten"] = r.exit
print("noon missing", r.op.isna().sum())


def show(label, z):
    ret = z[["op", "ten"]].div(z.entry, axis=0) - 1 - 0.0015
    day = ret.groupby(z.date).mean()
    print(
        label,
        len(z),
        len(day),
        day.mean().mul(100).round(3).tolist(),
        (day > 0).mean().round(3).tolist(),
        (day.op > day.ten).sum(),
    )


for label, z in [
    ("noon", r),
    ("broken", r[r.touched == 1]),
    ("all", x),
    ("sealed", x[x.sealed]),
    ("possible", x[x.possible]),
    ("pm", x[x.possible & (x.hit > "11:30")]),
    ("clean", x[x.possible & (x.op > x.floor) & (x.ten > x.floor)]),
]:
    show(label, z)
print(pd.crosstab(x.possible, x.sealed))
for label, z in [
    ("openable", x[x.possible]),
    ("afternoon", x[x.possible & (x.hit > "11:30")]),
]:
    delta = ((z.op - z.ten) / z.entry).groupby(z.date).mean().values
    n = len(delta)
    a = np.random.default_rng(42).integers(n, size=(5000, (n + 4) // 5, 1))
    indices = ((a + np.arange(5)) % n).reshape(5000, -1)[:, :n]
    print(label, np.quantile(delta[indices].mean(axis=1), [0.025, 0.975]) * 100)
