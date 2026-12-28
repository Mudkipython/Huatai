"""Export V0 in native LightGBM format. No raw quotes go to the server."""

import hashlib
import json

import pandas as pd
from lightgbm import LGBMClassifier

from five_test import FEATURES, OUT, PARAM


def export():
    x = pd.read_parquet(OUT / "panel15.parquet").sort_values(["code", "date"])
    model = LGBMClassifier(**PARAM).fit(x[FEATURES], x.sealed)
    path = OUT / "v0.txt"
    model.booster_.save_model(str(path))
    meta = {
        "through": str(x.date.max().date()),
        "rows": len(x),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    print(meta)
    (OUT / "v0.json").write_text(json.dumps(meta))


if __name__ == "__main__":
    export()
