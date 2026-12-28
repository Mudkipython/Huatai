from pathlib import Path

import numpy as np
import pandas as pd

from seal_models import orders

metrics = pd.read_csv("research/seal_metrics.csv")
dates = pd.read_csv("research/seal_daily.csv").date
p = pd.read_csv("out/seal/predictions.csv")
starts = np.random.default_rng(42).integers(len(dates), size=(5000, 15, 1))
idx = ((starts + np.arange(5)) % len(dates)).reshape(5000, -1)[:, : len(dates)]
lines = [
    "# 首次触及涨幅阈值与次日开盘退出",
    "",
    f"{dates.iloc[0]} 至 {dates.iloc[-1]}，共 {len(dates)} 个测试交易日。按收盘价是否等于估算涨停价判断封板。AUC 衡量排序，Brier 衡量概率误差，后者越低越好。",
    "",
    "|组|信号数|封板率|逻辑回归 AUC|LightGBM|XGBoost|集成|历史比例 Brier|集成 Brier|",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
]
for key, g in metrics.groupby("group"):
    m = g.set_index("model")
    lines.append(
        f"|{key}|{m.signals.iloc[0]}|{m.rate.iloc[0]:.1%}|"
        + "|".join(f"{m.auc[k]:.3f}" for k in ["logit", "lightgbm", "xgb", "ensemble"])
        + f"|{m.brier.prior_rate:.3f}|{m.brier.ensemble:.3f}|"
    )
lines += [
    "",
    "## 固定五个资金份额，未使用部分留现金",
    "",
    "每笔区间按日期循环分块重抽样（5 日一块，5000 次），未校正多重比较。缺价按零收益记，跌停开盘按标记价估值。",
    "",
    "|组|模型|委托|成交|成交封板率|每笔净收益|95% 区间|复合收益|最大回撤|缺价/跌停|",
    "|---|---|---:|---:|---:|---:|---|---:|---:|---:|",
]
for r in metrics.itertuples():
    if r.model == "prior_rate":
        continue
    q = orders(p[p.group == r.group], r.model).dropna(subset=["entry"])
    a = (
        (q.op / q.entry - 1 - 0.0015)
        .fillna(0)
        .groupby(q.date)
        .agg(["sum", "size"])
        .reindex(dates, fill_value=0)
    )
    totals = a.to_numpy()[idx].sum(axis=1)
    valid = totals[:, 1] > 0
    lo, hi = np.quantile(totals[valid, 0] / totals[valid, 1], [0.025, 0.975])
    lines.append(
        f"|{r.group}|{r.model}|{r.orders}|{r.fills}|{r.filled_seal:.1%}|{r.per_fill:+.3%}|{lo:+.2%} 至 {hi:+.2%}|{r.compound:+.2%}|{r.drawdown:.2%}|{r.missing}/{r.floor}|"
    )
lines += [
    "",
    "[方法和限制](../README.md#seal) · [汇总](seal_metrics.csv) · [逐日收益](seal_daily.csv)",
]
Path("research/seal.md").write_text("\n".join(lines) + "\n")

with Path("research/seal.md").open("a") as file:
    print(
        "\n## 正收益组合敏感性检查\n\n去掉净收益最高的三笔，观察每笔均值。仅为事后诊断。\n",
        file=file,
    )
    for r in metrics[metrics.per_fill > 0].itertuples():
        f = orders(p[p.group == r.group], r.model).dropna(subset=["entry"])
        s = (f.op / f.entry - 1 - 0.0015).fillna(0).sort_values()
        print(
            f"- {r.group} {r.model}，盈利 {(s > 0).sum()}/{len(s)}，均值 {s.mean():+.3%}，去掉前三笔后 {s.iloc[:-3].mean():+.3%}。",
            file=file,
        )
