"""One order per day. 20% notional, delayed exits block fresh orders."""

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from board_roll import CAL, ROOT

DATES = CAL[505:]


def execute(orders, daily):
    busy = DATES[0]
    rows = []
    for q in orders.itertuples():
        if q.dt < busy or pd.isna(q.entry):
            continue
        delayed = pd.isna(q.exit_px) or q.is_locked
        exit_day = q.next_day
        price = q.exit_px
        unresolved = False
        if delayed:
            d = daily.loc[q.code]
            z = d[
                (d.dt > q.next_day)
                & (d.volume > 0)
                & (d.op > np.floor(d.prev * 90 + 0.500001) / 100)
            ]
            if z.empty:
                exit_day = DATES[-1]
                price = 0.0
                unresolved = True
            else:
                first = z.iloc[0]
                price = first.op * first.factor / q.factor
                exit_day = first["dt"]
        busy = exit_day
        rows.append(
            {
                "signal": q.dt,
                "code": q.code,
                "entry": q.entry,
                "exit_day": exit_day,
                "adj_exit": price,
                "delayed": delayed,
                "unresolved": unresolved,
                "sealed": q.seal,
                "gross": price / q.entry - 1,
            }
        )
    return pd.DataFrame(
        rows,
        columns=[
            "signal",
            "code",
            "entry",
            "exit_day",
            "adj_exit",
            "delayed",
            "unresolved",
            "sealed",
            "gross",
        ],
    )


def stats(f, cost):
    returns = f.gross.astype(float) - cost
    daily = returns.groupby(f.exit_day).sum().reindex(DATES, fill_value=0) * 0.20
    nav = (1 + daily).cumprod()
    return dict(
        fills=len(f),
        delays=f.delayed.sum(),
        unresolved=f.unresolved.sum(),
        mean_bps=returns.mean() * 10000,
        win=(returns > 0).mean(),
        hit=f.sealed.mean(),
        net=nav.iloc[-1] - 1,
        drawdown=(nav / nav.cummax().clip(lower=1) - 1).min(),
        **{
            f"y{year}": (1 + daily[daily.index.year == year]).prod() - 1
            for year in (2024, 2025, 2026)
        },
    )


def report():
    daily = (
        pd.read_parquet(ROOT / "daily.parquet")
        .sort_values(["code", "dt"])
        .set_index("code")
    )
    daily["dt"] = pd.to_datetime(daily.dt)
    runs = []
    trades = []
    quality = []
    for t in [585, 600, 870]:
        for window in [252, 504]:
            x = pd.read_parquet(ROOT / f"pred{t}_{window}.parquet")
            assert x.dt.min() >= DATES.min() and x.next_day.max() <= DATES.max()
            names = ["gain_rank", "ridge", "return_tree"] + [
                n for n in x if n.startswith("seal_")
            ]
            assert np.isfinite(x[names]).all().all()
            for name in names:
                if name.startswith("seal_"):
                    quality.append(
                        {
                            "t": t,
                            "window": window,
                            "model": name,
                            "n": len(x),
                            "base": x.seal.mean(),
                            "auc": roc_auc_score(x.seal, x[name]),
                            "brier": brier_score_loss(x.seal, x[name]),
                        }
                    )
                orders = x.sort_values(
                    ["dt", name, "code"], ascending=[True, False, True]
                ).drop_duplicates("dt")
                for rule in ["top", "half"] if name == "seal_multi" else ["top"]:
                    q = orders if rule == "top" else orders[orders[name] >= 0.5]
                    f = execute(q, daily)
                    meta = {"t": t, "window": window, "model": name, "rule": rule}
                    trades.append(f.assign(**meta))
                    runs.append(
                        dict(
                            **meta,
                            signals=len(q),
                            **stats(f, 0.0015),
                            net30=stats(f, 0.003)["net"],
                        )
                    )
    pd.DataFrame(quality).to_csv(
        "research/board_quality.csv", index=False, float_format="%.7f"
    )
    pd.DataFrame(runs).to_csv(
        "research/board_metrics.csv", index=False, float_format="%.7f"
    )
    pd.concat(trades).to_parquet(ROOT / "trades.parquet", index=False)


if __name__ == "__main__":
    report()
