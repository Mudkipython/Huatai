"""Previous session valuation ablation. Same folds as six_train."""

import duckdb
import pandas as pd
from six_train import CAL, ROOT, FULL, fit, score
from six_eval import simulate, TIMES, select


def run():
    exits = pd.read_parquet(ROOT / "exits.parquet")
    exits["dt"] = pd.to_datetime(exits.dt)
    exits = exits.sort_values(["code", "dt"]).set_index("code")
    results = []
    calendar = pd.DataFrame({"dt": CAL, "prior": CAL.to_series().shift().values})
    for t in [600, 870]:
        c = duckdb.connect(config={"threads": 3, "memory_limit": "2GB"})
        c.register("dates", calendar)
        x = c.sql(f"""select e.*,v.pe_ttm,v.pb_mrq from 'out/six/events{t}.parquet' e join dates using(dt)
        left join 'data/five/valuation.parquet' v on e.code=v.stock_code and v.date=dates.prior order by e.dt,e.code""").df()
        x["nxt"] = pd.to_datetime(x.nxt)
        assert not x.duplicated(["code", "dt"]).any()
        cols = FULL + ["pe_ttm", "pb_mrq"]
        blocks = []
        for i in range(505, len(CAL) - 1, 60):
            days = CAL[i : min(i + 60, len(CAL) - 1)]
            a = x[(x.dt >= CAL[i - 505]) & (x.nxt < days[0])]
            blocks.append(score(x[x.dt.isin(days)], fit(a, cols), cols))
        for label, p in [
            ("full", pd.read_parquet(ROOT / f"pred{t}_504_full.parquet")),
            ("value", pd.concat(blocks)),
        ]:
            for s, m in TIMES.items():
                if m != t:
                    continue
                q = select(p, s, label)
                for gate in [False, True]:
                    orders = q[q.p_ret > 0] if gate else q
                    stats, _ = simulate(orders, exits, 0.0015)
                    results.append(
                        dict(strategy=s, model=label, positive=gate, **stats)
                    )
    pd.DataFrame(results).to_csv("research/six_value.csv", index=False)


if __name__ == "__main__":
    run()
