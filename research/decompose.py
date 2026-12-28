"""Audit fixed picks without changing any ranks. First open is a bar proxy."""

import json
from pathlib import Path

import pandas as pd

root = Path("out/minutes")
r = pd.read_csv(root / "ranks.csv")
pieces = []
for code, g in r.groupby("code"):
    bars = json.loads(Path(f"data/sina15/{code}.json").read_text())
    closes = {x["day"][:10]: float(x["close"]) for x in bars if "15:00:00" in x["day"]}
    opens = {x["day"][:10]: float(x["open"]) for x in bars if "09:45:00" in x["day"]}
    close = g.date.map(closes)
    op = g.exit_date.map(opens)
    g = g.copy()
    g["afternoon"] = close / g.entry - 1
    g["overnight"] = (op - close) / g.entry
    g["morning"] = (g.exit - op) / g.entry
    pieces.append(g)
r = pd.concat(pieces).sort_values(["date", "code"])
cols = ["afternoon", "overnight", "morning"]
assert not r[cols].isna().any().any()
assert (r[cols].sum(axis=1) - r.gross).abs().max() < 1e-8
for k in ["gain", "base", "tech"]:
    q = r[r.groupby("date")[k].rank(ascending=False, method="first") <= 5].copy()
    q.loc[q.unfilled, cols] = 0
    out = q.groupby("date")[cols].mean()
    print(k, out.mean(), out.mean().sum())
    out.to_csv(root / f"{k}_parts.csv")
