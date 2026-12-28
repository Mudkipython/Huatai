"""Private research feed. Never submits trades."""

import hashlib
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import lightgbm as lgb
import pandas as pd
import requests

from seal import FEATURES, TECH, indicators
from sina import BASE

TZ = ZoneInfo("Asia/Shanghai")
STORE = Path("state")


def now():
    return datetime.now(TZ)


def quotes(codes, *, detail=False):
    if len(codes)<=60:
        return batch(codes,detail)

    def safe(chunk):
        for attempt in range(2):
            try:
                return batch(chunk,detail)
            except requests.RequestException:
                pass
        return {}

    with ThreadPoolExecutor(5) as pool:
        chunks=[codes[i:i+60] for i in range(0,len(codes),60)]
        return {k:v for result in pool.map(safe,chunks) for k,v in result.items()}


def batch(codes,detail=False):
    data = {}
    for i in range(0, len(codes), 60):
        res = requests.get(
            "https://qt.gtimg.cn/q=" + ",".join(codes[i : i + 60]), timeout=6
        )
        res.raise_for_status()
        for line in res.content.decode("gb18030", errors="replace").splitlines():
            try:
                a = line.split('"')[1].split("~")
                code = line.split("=")[0].removeprefix("v_")
                if a[2] != code[2:]:
                    continue
                data[code] = {
                    "name": a[1],
                    "last": float(a[3]),
                    "prev": float(a[4]),
                    "high": float(a[33]),
                    "cap": float(a[47]),
                    "at": a[30],
                }
                if detail:
                    data[code].update(opening=float(a[5]),low=float(a[34]),vol=float(a[6])*100,
                                      bid=float(a[9] or 0),ask=float(a[19] or 0),
                                      bidlots=float(a[10] or 0),asklots=float(a[20] or 0),
                                      floor=float(a[48] or 0))
            except (ValueError, IndexError):
                continue
    return data


def first(rows, day, q):
    cutoff = day + " 09:45:00"
    rows = [r for r in rows if r["day"] <= cutoff]
    if len(rows) < 100 or rows[-1]["day"] != cutoff or rows[-2]["day"][:10] == day:
        raise ValueError("incomplete bars")
    b = pd.DataFrame(rows)
    if not b.day.is_monotonic_increasing or not b.day.is_unique:
        raise ValueError("order")
    b["date"] = b.day.str[:10]
    for k in ["open", "high", "low", "close", "volume", "amount"]:
        b[k] = b[k].astype(float)
    a = b.iloc[-1]
    p = q["prev"]
    if abs(b.close.iloc[-2] - p) > 0.005:
        return None
    if not (a.high + 1e-8 >= p * 1.08 and a.high < q["cap"] and a.volume > 0):
        return None
    t = indicators(b).iloc[-1]
    f = [
        0,
        a.close / p - 1,
        a.close / a.open - 1,
        a.close / a.high - 1,
        (a.high - a.low) / p,
        a.open / p - 1,
        a.volume / b.volume.iloc[-17:-1].mean(),
        math.log1p(a.amount),
        b.close.iloc[-2] / b.close.iloc[-18] - 1,
        0,
        *t[TECH],
    ]
    if not all(map(math.isfinite, f)):
        raise ValueError("invalid features")
    return list(map(float, f))


def candidate(item):
    code, q, day = item
    try:
        r = requests.get(
            BASE,
            params={"symbol": code, "scale": 15, "ma": "no", "datalen": 320},
            timeout=7,
        )
        r.raise_for_status()
        f = first(r.json(), day, q)
        return (code, f, False)
    except (
        requests.RequestException,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        ZeroDivisionError,
    ):
        return (code, None, True)


def fresh(q, stamp):
    try:
        age = (
            stamp - datetime.strptime(q["at"], "%Y%m%d%H%M%S").replace(tzinfo=TZ)
        ).total_seconds()
        return -10 <= age <= 120 and q["prev"] > 0 and q["last"] > 0
    except ValueError:
        return False


def scan(probe=False):
    stamp = now()
    day = stamp.date().isoformat()
    if not probe and not (
        "09:45" <= stamp.strftime("%H:%M") < "09:50" and stamp.weekday() < 5
    ):
        return
    meta = json.loads(Path("v0.json").read_text())
    assert hashlib.sha256(Path("v0.txt").read_bytes()).hexdigest() == meta["sha256"]
    model = lgb.Booster(model_file="v0.txt")
    if model.feature_name() != FEATURES or meta["through"] >= day:
        raise ValueError("model")
    from paper.universe import universe
    codes = universe()
    q = quotes(codes)
    stamp = now()
    valid = {k: v for k, v in q.items() if k in codes and fresh(v, stamp)}
    eligible = [
        (k, v, day)
        for k, v in valid.items()
        if not any(t in v["name"].upper() for t in ["ST", "退", "N", "C"])
        and v["high"] >= v["prev"] * 1.08 - 1e-8
        and abs(v["cap"] - 1.1 * v["prev"]) <= 0.006
    ]
    with ThreadPoolExecutor(3) as pool:
        found = list(pool.map(candidate, eligible))
    features = {k: f for k, f, _ in found if f}
    errors = sum(e for _, _, e in found)
    ranked = []
    if features:
        probs = model.predict(
            pd.DataFrame(features.values(), columns=FEATURES), num_threads=1
        )
        ranked = sorted(zip(features, map(float, probs)), key=lambda x: (-x[1], x[0]))
    state = "none"
    pick = None
    if len(valid) < 0.95 * len(codes) or errors:
        state = "stale"
    elif ranked and ranked[0][1] >= 0.5:
        code, prob = ranked[0]
        final = quotes([code]).get(code)
        if not final or not fresh(final, now()) or final["last"] >= final["cap"]:
            state = "blocked"
        else:
            state = "ready"
            pick = {
                "code": code[2:],
                "name": final["name"],
                "price": final["last"],
                "score": round(prob, 4),
                "quote": final["at"],
            }
    end = now()
    if not probe and end.strftime("%H:%M") >= "09:50":
        state, pick = "expired", None
    public = {
        "date": day,
        "asof": end.isoformat(),
        "trained": meta["through"],
        "coverage": len(valid),
        "total": len(codes),
        "state": "probe" if probe else state,
        "pick": None if probe else pick,
        "checked": len(eligible),
        "errors": errors,
        "scored": len(ranked),
    }
    path = STORE / ("probe.json" if probe else day + ".json")
    record = {
        "public": public,
        "features": features,
        "ranked": ranked,
        "model": meta,
        "quotes": valid,
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, allow_nan=False))
    if probe:
        tmp.replace(path)
    else:
        os.link(tmp, path)
        tmp.unlink()
    print({k: v for k, v in public.items() if k != "pick"}, flush=True)


if __name__ == "__main__":
    scan("--probe" in sys.argv)
