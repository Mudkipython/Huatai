from pathlib import Path

import pandas as pd

root = Path("research")
cov = pd.read_csv(root / "five_coverage.csv")
m = pd.concat([pd.read_csv(root / f"five_metrics_{n}.csv") for n in [15, 5]])
lines = [
    "# 冻结模型跨年回溯",
    "",
    "[冻结记录](frozen.md) · [方法和局限](../README.md#five) · [覆盖明细](five_coverage.csv) · [开盘核对](five_open.csv)",
    "",
    f"2022-01-04 至 2026-12-25，固定名单 600 只，五分钟线 {cov.n.sum():,} 根。按信号日计，独立段最迟于 2026-06-29 退出；此前开发覆盖的日期单列。名单来自 2026 年，历史检验仍有存续偏差。",
    "",
    "|年|有行情股票|日线活跃股日|有分钟线股日|48 根完整股日|五分钟根数|末价与日线不同股日|",
    "|---|---:|---:|---:|---:|---:|---:|",
]
for r in cov.itertuples():
    lines.append(
        f"|{r.calendar_date}|{r.has_bars}|{r.active:,}|{r.present:,}|{r.full:,}|{r.n:,}|{r.mismatch:,}|"
    )
for n in [15, 5]:
    lines += [
        "",
        f"## {n} 分钟 · " + ("主检验" if n == 15 else "周期敏感性"),
        "",
        f"[逐日组合收益](five_daily_{n}.csv) · [含缺价和跌停的完整结果](five_metrics_{n}.csv)",
    ]
    for protocol in ["rolling", "fixed"]:
        a = m[(m.period == n) & (m.protocol == protocol)]
        lines += [
            "",
            "### "
            + (
                "扩窗重训，每五日一次"
                if protocol == "rolling"
                else "仅以 2022 年训练，之后权重不变"
            ),
            "",
            "各列为当段复合净收益，年度行按年重置。2026 独立段不足一年。",
            "",
            "|信号期|交易日|V0|TwoStage|Hybrid|",
            "|---|---:|---:|---:|---:|",
        ]
        for key, frame in a.groupby("year", sort=False):
            label = {
                "independent": "独立段合计",
                "overlap": "开发重叠段",
                "2026": "2026 独立段",
            }.get(key, key)
            lines.append(
                f"|{label}|{frame.days.iloc[0]}|"
                + "|".join(f"{v:+.2%}" for v in frame.net)
                + "|"
            )
        lines += [
            "",
            "独立段逐笔与风险统计。最大回撤按日终净值计算，包含空仓日。",
            "",
            "|策略|委托|模拟成交|单笔净收益|胜率|封板率|最大回撤|缺价/跌停/跨参考价变化|",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for r in a[a.year == "independent"].itertuples():
            lines.append(
                f"|{r.rule}|{r.orders}|{r.fills}|{r.mean:+.3%}|{r.win:.1%}|{r.hit:.1%}|{r.dd:.2%}|{r.missing}/{r.locked}/{r.actions}|"
            )
(root / "five.md").write_text("\n".join(lines) + "\n")
