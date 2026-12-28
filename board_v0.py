"""Train a separate V0-compatible artifact on the board's 09:45 events."""

import hashlib
import json

import duckdb
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier

from board_roll import CAL, PARAM, ROOT, panel
from seal import FEATURES, indicators


def prepare(rebuild=True):
    c = duckdb.connect(config={"threads": 5, "memory_limit": "4GB"})
    x, _ = panel(585)
    x = x[(x.dayhigh >= x.prev * 1.08 - 1e-8) & (x.dayhigh < x.cap)]
    codes = x[["code"]].drop_duplicates()
    c.register("codes", codes)
    print(len(x), len(codes), flush=True)
    for y in range(2022, 2027) if rebuild else []:
        c.execute(f"""copy (select code, date dt,
         (hour(ts)*60+minute(ts)+14)//15 slot,
         arg_min(o,ts) as dayopen,max(h) high,min(l) low,arg_max(px,ts) as close,
         sum(v) volume,sum(amt) amount
         from 'out/board/board{y}.parquet' semi join codes using(code)
         group by all order by code,dt,slot)
         to 'out/board/agg{y}.parquet' (format parquet)""")
        print(y, flush=True)
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(3) as pool:
        parts = list(pool.map(generate, np.array_split(np.sort(x.code.unique()), 48)))
    tech = pd.concat(parts, ignore_index=True)
    out = x.merge(tech, on=["code", "dt"], validate="1:1")
    out["slot"] = out["at_cap"] = 0
    out["jump"] = out.lastpx / out.dayopen - 1
    out["span"] = (out.dayhigh - out.daylow) / out.prev
    out["flow"] = np.log1p(out.turnover)
    out = out[np.isfinite(out[FEATURES]).all(axis=1)].sort_values(["dt", "code"])
    out.to_parquet(ROOT / "v0panel.parquet", index=False)
    return out


def generate(codes):
    c = duckdb.connect(
        config={
            "threads": 1,
            "memory_limit": "1GB",
            "temp_directory": str(ROOT / ("tmp" + codes[0])),
        }
    )
    a = c.sql(f"""select * from 'out/board/agg*.parquet' where code between '{codes[0]}' and '{codes[-1]}'
               order by code,dt,slot""").df()
    a["date"] = pd.to_datetime(a.dt)
    frames = []
    for code, b in a.groupby("code", sort=False):
        f = indicators(b)
        f["vol_ratio"] = b.volume / b.volume.shift().rolling(16).mean()
        f["prior"] = b.close.shift() / b.close.shift(17) - 1
        f["code"] = code
        f["dt"] = b.date
        frames.append(f[b.slot == 39])
    return pd.concat(frames, ignore_index=True)


def train(x):
    for w in (252, 504):
        blocks = []
        for i in range(505, len(CAL) - 1, 20):
            dates = CAL[i : min(i + 20, len(CAL) - 1)]
            a = x[(x.dt >= CAL[i - w - 1]) & (x.next_day < dates[0])]
            b = x[x.dt.isin(dates)].copy()
            assert a.next_day.max() < dates[0]
            if not b.empty:
                b["V0"] = (
                    LGBMClassifier(**PARAM)
                    .fit(a[FEATURES], a.seal)
                    .predict_proba(b[FEATURES])[:, 1]
                )
                blocks.append(b)
        pd.concat(blocks).to_parquet(ROOT / f"v0pred{w}.parquet", index=False)
    model = LGBMClassifier(**PARAM).fit(x[FEATURES], x.seal)
    path = ROOT / "v0.txt"
    model.booster_.save_model(str(path))
    meta = {
        "through": str(x.dt.max().date()),
        "rows": len(x),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    print(meta)
    (ROOT / "v0.json").write_text(json.dumps(meta))


if __name__ == "__main__":
    train(prepare())
