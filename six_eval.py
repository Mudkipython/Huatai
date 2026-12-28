import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from paper.six import TIMES, select
from six_train import CAL, ROOT


def simulate(orders, exits, cost):
    cash = 100000.0
    busy = CAL[0]
    results = []
    for q in orders.itertuples():
        if q.dt < busy or not q.fill:
            continue
        qty = int(cash * 0.2 / (100 * q.buy)) * 100
        if qty <= 0:
            continue
        delay = pd.isna(q.sell)
        end = q.nxt
        price = q.sell * q.sf / q.factor
        lost = False
        if delay:
            a = exits.loc[[q.code]] if q.code in exits.index else exits.iloc[:0]
            a = a[a.dt > q.nxt]
            if a.empty:
                end = CAL[-1]
                price = 0.0
                lost = True
            else:
                z = a.iloc[0]
                end = z["dt"]
                price = z.sell * z.sf / q.factor
        busy = end
        pnl = (price - q.buy * (1 + cost)) * qty
        cash += pnl
        results.append([q.dt, q.code, qty, q.buy, end, price, pnl, cash, delay, lost])
    f = pd.DataFrame(
        results,
        columns=[
            "signal",
            "code",
            "qty",
            "buy",
            "end",
            "adj_exit",
            "pnl",
            "cash",
            "delayed",
            "lost",
        ],
    )
    nav = np.r_[100000, f.cash.to_numpy(dtype=float)]
    stats = {
        "signals": len(orders),
        "fills": len(f),
        "delay": f.delayed.sum(),
        "lost": f.lost.sum(),
        "win": (f.pnl > 0).mean(),
        "net": cash / 100000 - 1,
        "dd": (nav / np.maximum.accumulate(nav) - 1).min(),
    }
    for year in (2024, 2025, 2026):
        a = f[pd.to_datetime(f.end).dt.year == year]
        stats[f"y{year}"] = a.pnl.sum() / (
            100000 + f.loc[pd.to_datetime(f.end).dt.year < year, "pnl"].sum()
        )
    return stats, f


if __name__ == "__main__":
    exits = pd.read_parquet(ROOT / "exits.parquet")
    exits["dt"] = pd.to_datetime(exits.dt)
    exits = exits.sort_values(["code", "dt"]).set_index("code")
    metrics = []
    quality = []
    logs = []
    for t in [600, 870]:
        for w, m in [
            (504, "rule"),
            (252, "base"),
            (504, "base"),
            (252, "full"),
            (504, "full"),
        ]:
            x = pd.read_parquet(
                ROOT / f"pred{t}_{w}_{'full' if m == 'rule' else m}.parquet"
            )
            if m != "rule":
                v = x.dropna(subset=["ret"])
                quality.append(
                    dict(
                        t=t,
                        w=w,
                        method=m,
                        n=len(x),
                        n_return=len(v),
                        mae=(v.ret - v.p_ret).abs().mean(),
                        **{
                            k: roc_auc_score(a[k], a["p_" + k])
                            for k, a in [("seal", x), ("fill", x), ("risk", v)]
                        },
                    )
                )
            for s, time in TIMES.items():
                if t != time:
                    continue
                q = select(x, s, m)
                stats, f = simulate(q, exits, 0.0015)
                meta = {"strategy": s, "method": m, "window": w if m != "rule" else 0}
                metrics.append(
                    dict(**meta, **stats, net30=simulate(q, exits, 0.003)[0]["net"])
                )
                logs.append(f.assign(**meta))
    pd.DataFrame(metrics).sort_values("strategy").to_csv(
        "research/six_metrics.csv", index=False, float_format="%.7f"
    )
    pd.DataFrame(quality).to_csv(
        "research/six_quality.csv", index=False, float_format="%.7f"
    )
    pd.concat(logs).to_parquet(ROOT / "trades.parquet", index=False)
