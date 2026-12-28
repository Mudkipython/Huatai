import json

import pandas as pd

from six_data import ROOT

if __name__ == "__main__":
    a = pd.read_parquet("out/board/daily.parquet").sort_values(["code", "dt"])
    sec = pd.read_csv("data/industry.csv")
    assert sec.updateDate.max() <= "2026-12-25"
    names = dict(zip(sec.code.str[3:], sec.industry.fillna("")))
    a = a.dropna(subset=["volume", "px", "prev"]).groupby("code").tail(20)
    seed = {
        "through": str(a.dt.max()),
        "stocks": {
            k: [names.get(k, ""), list(zip(g.volume, g.px / g.prev))]
            for k, g in a.groupby("code")
            if len(g) == 20 and (g.prev > 0).all()
        },
    }
    (ROOT / "seed.json").write_text(json.dumps(seed, allow_nan=False))
