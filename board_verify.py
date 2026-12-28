"""Checks of execution sensitivity. Do not optimize on these results."""

import duckdb
import pandas as pd
from sklearn.metrics import roc_auc_score

from board_eval import ROOT, execute, stats


def verify():
    d = (
        pd.read_parquet(ROOT / "daily.parquet")
        .sort_values(["code", "dt"])
        .set_index("code")
    )
    d["dt"] = pd.to_datetime(d.dt)
    c = duckdb.connect(config={"threads": 4, "memory_limit": "2GB"})
    exits = c.sql("""select b.code,b.date next_day, b.o*d.factor alt_px from 'out/board/board*.parquet' b
        join 'out/board/daily.parquet' d on b.code=d.code and b.date=d.dt
        where cast(b.ts as time)='09:40:00' and b.v>0 and b.o>floor(d.prev*90+.500001)/100""").df()
    exits["next_day"] = pd.to_datetime(exits.next_day)
    sample = {
        s[2:] for s in (ROOT.parent.parent / "research/sample.txt").read_text().split()
    }
    audit = []
    for w in [252, 504]:
        for model in ["gain_rank", "return_tree", "seal_multi", "V0"]:
            path = f"v0pred{w}" if model == "V0" else f"pred585_{w}"
            x = pd.read_parquet(ROOT / (path + ".parquet"))
            for pool in ["board", "sample"]:
                s = x if pool == "board" else x[x.code.isin(sample)]
                auc = (
                    roc_auc_score(s.seal, s[model])
                    if model in ["V0", "seal_multi"]
                    else None
                )
                q = s.sort_values(
                    ["dt", model, "code"], ascending=[True, False, True]
                ).drop_duplicates("dt")
                if model == "V0":
                    q = q[q.V0 >= 0.50]
                q = q.merge(exits, on=["code", "next_day"], how="left", validate="1:1")
                for clock in ["open", "09:35"]:
                    if clock == "09:35":
                        q["exit_px"] = q.alt_px / q.factor
                        q["is_locked"] = q.alt_px.isna()
                    f = execute(q, d)
                    audit.append(
                        dict(
                            window=w,
                            model=model,
                            pool=pool,
                            exit=clock,
                            auc=auc,
                            candidates=len(s),
                            signals=len(q),
                            **stats(f, 0.0015),
                            net30=stats(f, 0.003)["net"],
                        )
                    )
    pd.DataFrame(audit).to_csv(
        "research/board_sensitivity.csv", index=False, float_format="%.7f"
    )
    folds = pd.read_csv("research/board_folds.csv")
    assert (folds.last_exit < folds.start_test).all()
    for _, g in folds.groupby(["minute", "window"]):
        assert (g.start_test.values[1:] > g.end_test.values[:-1]).all()
    assert len(folds) == 216
    print("checked", len(folds), "folds")


if __name__ == "__main__":
    verify()
