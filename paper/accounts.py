"""Closed sandbox. Only public market data GETs. No brokerage integration."""

import fcntl
import json
import math
import os
import sys
from pathlib import Path

import pandas as pd

from paper.scan import fresh, now, quotes
from paper.six import FULL, TIMES, candidates, load_models, score, select
from paper.universe import universe

DIR = Path("state/six")
BOOK = DIR / "accounts.json"
SEED = DIR / "seed.json"
MODES = ("rule", "full")


def initial():
    return {
        s + "_" + m: {"cash": 100000.0, "position": None, "orders": []}
        for s in TIMES
        for m in MODES
    }


def store(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False))
    os.replace(tmp, path)


def frame(data, seed, day):
    rows = []
    for code, q in data.items():
        if code not in seed["stocks"] or "ST" in q["name"].upper() or "退" in q["name"]:
            continue
        sector, h = seed["stocks"][code]
        adv = sum(z[0] for z in h) / 20
        if (
            adv <= 0
            or q["vol"] <= 0
            or q["low"] <= 0
            or q["high"] > q["cap"]
            or abs(q["prev"] * 1.1 - q["cap"]) > 0.006
        ):
            continue
        rows.append(
            {
                "code": code,
                "dt": day,
                "prev": q["prev"],
                "lastpx": q["last"],
                "cap": q["cap"],
                "vol": q["vol"],
                "opening": q["opening"],
                "high": q["high"],
                "low": q["low"],
                "industry": sector or None,
                "adv": adv,
                "mom": math.prod(z[1] for z in h[-5:]) - 1,
            }
        )
    return pd.DataFrame(rows)


def decide(accounts, data, seed, day, t):
    x = frame(data, seed, day)
    if len(x) < 2400 or seed["through"] >= day:
        raise ValueError("history coverage/date")
    x = candidates(x, t)
    if not x.empty:
        x = score(x, load_models(DIR, t), FULL)
    for name, a in accounts.items():
        s, m = name.split("_")
        if TIMES[s] != t or a["position"] or any(o["day"] == day for o in a["orders"]):
            continue
        sub = x if x.empty else select(x, s, m)
        order = {"day": day, "status": "none", "eligible": int(x[s].sum())}
        if len(sub):
            r = sub.iloc[0]
            order.update(
                status="pending",
                code=r.code,
                reference=float(r.lastpx),
                quote=data[r.code]["at"],
                pred={
                    k: float(r[k])
                    for k in ["p_fill", "p_ret", "p_seal", "p_risk", "score"]
                },
            )
        a["orders"].append(order)


def trade(a, q, day, action):
    p = a["position"]
    if action == "sell":
        if (
            not p
            or p["day"] >= day
            or not q
            or q["bid"] <= q["floor"]
            or q["bidlots"] * 100 < p["qty"]
        ):
            return
        a["cash"] = round(a["cash"] + q["bid"] * p["qty"], 2)
        a["orders"][-1].update(
            status="closed",
            exit_day=day,
            exit_at=q["at"],
            exit=q["bid"],
            pnl=round(q["bid"] * p["qty"] - p["cost"], 2),
        )
        a["position"] = None
        return
    o = a["orders"][-1]
    if p or o["status"] != "pending" or o["day"] != day:
        return
    o["status"] = "unfilled"
    if not q or not 0 < q["ask"] < q["cap"] or q["at"] <= o["quote"]:
        return
    qty = 100 * int(a["cash"] * 0.2 / (100 * q["ask"]))
    if qty <= 0 or q["asklots"] * 100 < qty:
        return
    cost = round(qty * q["ask"] * 1.0015, 2)
    a["cash"] = round(a["cash"] - cost, 2)
    a["position"] = {
        "day": day,
        "code": o["code"],
        "name": q["name"],
        "qty": qty,
        "cost": cost,
    }
    o.update(status="held", buy=q["ask"], qty=qty, buy_at=q["at"])


def run():
    stamp = now()
    day = stamp.date().isoformat()
    minute = stamp.hour * 60 + stamp.minute
    accounts = json.loads(BOOK.read_text()) if BOOK.exists() else initial()
    if "--status" in sys.argv:
        for k, a in accounts.items():
            print(k, a["cash"], a["position"], len(a["orders"]))
        return
    probe = "--probe" in sys.argv
    if "--close" in sys.argv:
        if minute < 905:
            raise ValueError("before close")
        minute = 905
    if not probe and (
        stamp.weekday() > 4 or minute not in (575, 576, 600, 605, 870, 875, 905)
    ):
        return
    if not probe and minute in (575, 576, 605, 875):
        targets = set()
        for a in accounts.values():
            if a["position"]:
                targets.add(a["position"]["code"])
            if a["orders"] and a["orders"][-1]["status"] == "pending":
                targets.add(a["orders"][-1]["code"])
        codes = [("sh" if c.startswith("60") else "sz") + c for c in sorted(targets)]
        if not codes:
            return
    else:
        codes = universe()
    raw = quotes(codes, detail=True)
    current = now()
    data = {
        k[2:]: q
        for k, q in raw.items()
        if "floor" in q
        and (probe or minute == 905 or fresh(q, current))
        and q["at"][:8] == day.replace("-", "")
    }
    if (probe or minute in (600, 870, 905)) and len(data) < 0.95 * len(codes):
        raise ValueError("stale feed")
    seed = json.loads(SEED.read_text())
    if probe:
        from datetime import timedelta

        for t in [600, 870]:
            decide(
                initial(), data, seed, (stamp.date() + timedelta(days=1)).isoformat(), t
            )
        print("probe only", len(data))
        return
    if current.strftime("%Y%m%d%H%M") != stamp.strftime("%Y%m%d%H%M"):
        raise ValueError("late")
    if minute == 905:
        if len([q for q in data.values() if q["at"][8:12] >= "1457"]) < 0.95 * len(
            codes
        ):
            raise ValueError("incomplete close")
        if seed["through"] < day:
            for k, q in data.items():
                if k in seed["stocks"] and q["vol"] > 0:
                    h = seed["stocks"][k][1]
                    h.append([q["vol"], q["last"] / q["prev"]])
                    del h[:-20]
            seed["through"] = day
            store(SEED, seed)
        return
    for account in accounts.values():
        for order in account["orders"][-1:]:
            if order["status"] == "pending" and order["day"] < day:
                order["status"] = "expired"
    data = {k: q for k, q in data.items() if q["at"][8:12] == stamp.strftime("%H%M")}
    if minute in (600, 870):
        if len(data) < 0.95 * len(codes):
            raise ValueError("minute coverage")
        decide(accounts, data, seed, day, minute)
    else:
        for name, a in accounts.items():
            if minute in (575, 576) and a["position"]:
                trade(a, data.get(a["position"]["code"]), day, "sell")
            elif minute == TIMES[name.split("_")[0]] + 5 and a["orders"]:
                trade(a, data.get(a["orders"][-1].get("code")), day, "buy")
    store(BOOK, accounts)
    print(stamp, len(data), "accounts", len(accounts))


if __name__ == "__main__":
    os.umask(0o077)
    with (DIR / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if "--init" in sys.argv:
            if not BOOK.exists():
                store(BOOK, initial())
        else:
            run()
