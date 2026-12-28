from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score

from compare import CLASS, KEY, OUT, REG
from report import interval


def choose(p, name, matched):
    if matched:
        p = p[p.groupby(KEY).code.transform("size") >= 2]
    elif name == "Hybrid":
        base = choose(p, "V0", False)
        return base[base.TwoStage > 0]
    elif name in CLASS:
        p = p[p[name] >= 0.5]
    else:
        p = p[p[name] > 0]
    q = p.sort_values(KEY + [name, "code"], ascending=[True, True, False, True])
    if matched:
        q = q.drop_duplicates(KEY)
    return q.groupby("date").head(5)


def run():
    p = pd.read_csv(OUT / "compare.csv")
    dates = pd.read_csv("data/daily/sh603222.csv").date.tolist()[50:-1]
    rows = []
    daily = pd.DataFrame(index=pd.Index(dates, name="date"))
    report = [
        "# 8% 信号对照实验",
        "",
        f"{dates[0]} 至 {dates[-1]}，{len(dates)} 日，{len(p)} 个信号。V0 的每个封板概率均与上一版对齐。",
        "",
        "## 封板预测与收益门槛",
        "",
        "分类按概率至少 50%，回归按预测净收益大于零。每笔按模拟成交数平均，组合每天最多五份，每份 20%。区间是相对 V0 的日均组合收益差，单位 bp。",
        "",
    ]
    for mode in ["gate", "matched"]:
        if mode == "matched":
            report += [
                "",
                "## 同时刻、相同委托额度",
                "",
                "每个时刻至少两只可选时取排名第一只，每天最多前五个时刻。没有门槛。首行 Random 为同刻均匀随机选择的数学期望，成交数为期望值。区间相对 Random。",
                "",
            ]
        report += [
            "|模型|AUC|Brier|委托|成交|成交封板率|每笔净收益|累计|最大回撤|日均差及 95% 区间 (bp)|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for name in (
            (["Random"] if mode == "matched" else [])
            + CLASS
            + REG
            + (["LambdaMART"] if mode == "matched" else ["Hybrid"])
        ):
            if name == "Random":
                keys = choose(p, "V0", True)[KEY]
                q = p.merge(keys, on=KEY)
                weights = 1 / q.groupby(KEY).code.transform("size")
            else:
                q = choose(p, name, mode == "matched")
                weights = pd.Series(1.0, index=q.index)
            fills = weights * q.entry.notna()
            y = q.y.fillna(0) * weights
            s = y.groupby(q.date).sum().reindex(dates, fill_value=0) / 5
            daily[mode + "_" + name] = s
            if name == ("V0" if mode == "gate" else "Random"):
                ref = s
            delta = (s - ref) * 10000
            lo, hi = interval(delta)
            nav = (1 + s).cumprod()
            dd = (nav / nav.cummax().clip(lower=1) - 1).min()
            auc = roc_auc_score(p.sealed, p[name]) if name in CLASS else np.nan
            brier = brier_score_loss(p.sealed, p[name]) if name in CLASS else np.nan
            precision = (q.sealed * fills).sum() / fills.sum()
            avg = y.sum() / fills.sum()
            rows.append(
                {
                    "mode": mode,
                    "model": name,
                    "auc": auc,
                    "brier": brier,
                    "orders": weights.sum(),
                    "fills": fills.sum(),
                    "seal": precision,
                    "net": avg,
                    "compound": nav.iloc[-1] - 1,
                    "dd": dd,
                    "missing": (fills * q.op.isna()).sum(),
                    "locked": (fills * q.locked).sum(),
                    "delta_bp": delta.mean(),
                    "low": lo,
                    "high": hi,
                }
            )
            report.append(
                f"|{name}|{auc:.3f}|{brier:.3f}|{weights.sum():.0f}|{fills.sum():.1f}|{precision:.1%}|{avg:+.3%}|{nav.iloc[-1] - 1:+.2%}|{dd:.2%}|{delta.mean():+.1f} [{lo:.1f}, {hi:.1f}]|".replace(
                    "nan", "—"
                )
            )
    np.testing.assert_allclose(
        daily.gate_V0, pd.read_csv("research/seal_daily.csv")["8%_lightgbm"], atol=1e-12
    )
    pd.DataFrame(rows).to_csv("research/compare_metrics.csv", index=False)
    daily.to_csv("research/compare_daily.csv")
    report += [
        "",
        "按连续五日循环分块重抽样 5000 次，未校正多重比较。对照为同一时期的探索性分析。详见 [方法及限制](../README.md#compare) 和 [缺价及跌停计数](compare_metrics.csv)。",
    ]
    Path("research/compare.md").write_text("\n".join(report) + "\n")


if __name__ == "__main__":
    run()
