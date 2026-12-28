import numpy as np
import pandas as pd


def interval(delta):
    # Circular moving blocks, Resampling aligned dates preserves paired differences.
    x = np.asarray(delta)
    n = len(x)
    starts = np.random.default_rng(42).integers(n, size=(5000, (n + 4) // 5))
    idx = ((starts[:, :, None] + np.arange(5)) % n).reshape(5000, -1)[:, :n]
    return np.quantile(x[idx].mean(axis=1), [0.025, 0.975])


def report(daily, ranks, panel, raw, available, out, cost, groups):
    names = {
        "pool": "全池等权",
        "gain": "涨幅前五",
        "base": "基础模型",
        "tech": "加八类指标",
    }
    lines = [
        "# 午间选股 · 15 分钟行情试验",
        "",
        (
            f"新浪分钟线与 BaoStock 日线配对 {len(available)} 只。信号 {len(raw)} 条，可用 {len(panel)} 条。"
            f"测试信号日 {daily.index.min()} 至 {daily.index.max()}，共 {len(daily)} 日，"
            f"{len(ranks)} 条候选记录，其中 {(daily.n > 5).sum()} 天超过五只。"
        ),
        "",
        (
            "11:30 选股，13:15 收盘价模拟入场，下一交易日 10:00 模拟退出。每笔往返扣 15 bp，涨停未买入的份额保留现金。"
            "下表按信号日等权，胜率为组合净收益为正的日期占比。"
        ),
        "",
        "|策略|模拟入场次数|平均毛收益|平均净收益|正收益日占比|复合收益|最大回撤|",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, name in names.items():
        s = daily[key]
        nav = (1 + s).cumprod()
        dd = (nav / nav.cummax().clip(lower=1) - 1).min()
        k = daily.n if key == "pool" else daily.n.clip(upper=5)
        gross = s + cost * daily[key + "_fills"] / k
        lines.append(
            f"|{name}|{daily[key + '_fills'].sum()}|{gross.mean():+.3%}|{s.mean():+.3%}|{(s > 0).mean():.1%}|{nav.iloc[-1] - 1:+.2%}|{dd:.2%}|"
        )
    lines += [
        "",
        "## 模型之间的逐日比较",
        "",
        "加指标模型减去各基准，单位为基点（1 bp = 0.01 个百分点）。区间用五日循环分块重抽样 5,000 次估算，只反映本期波动。",
        "",
    ]
    for key in ["gain", "base", "pool"]:
        delta = (daily.tech - daily[key]) * 10000
        low, high = interval(delta)
        lines.append(
            f"- 相对{names[key]}，平均 {delta.mean():+.2f} bp，95% 区间 [{low:+.2f}, {high:+.2f}]，仅看候选超过五只的日期为 {delta[daily.n > 5].mean():+.2f} bp。"
        )
    lines += [
        "",
        "## 逐组移除指标",
        "",
        "完整模型减去移除该组后重训的模型。正数表示保留该组在本样本表现更好。不同指标有重叠，多次比较仅供探索。",
        "",
    ]
    for key in groups:
        lines.append(
            f"- {key}　{(daily.tech - daily['without_' + key]).mean() * 10000:+.2f} bp"
        )
    lines += [
        "",
        "## 数据检查",
        "",
        f"- 测试候选中涨停未入场 {ranks.unfilled.sum()} 条，退出时触跌停 {ranks.locked.sum()} 条，其中当日仍无法退出按标记价计 {ranks.exit_clock.eq('mark').sum()} 条。",
        f"- 测试候选中跨日参考价异常 {ranks.action.sum()} 条，信号日两源收盘价不一致 {ranks.mismatch.sum()} 条，全天成交量偏差超过 1% 的有 {(ranks.volume_error > 0.01).sum()} 条。",
        f"- 全期信号缺入场或退出价 {raw[['entry', 'exit']].isna().any(axis=1).sum()} 条。缺失样本不参与模型比较。",
        "- 当前股票名单抽样，有幸存者偏差。未模拟整手、排队和实际滑点，跨日除权未补偿。复合收益是假设每期复投的序列，不能视为实盘收益。",
    ]
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    pd.DataFrame(
        {name: (1 + daily[key]).cumprod() for key, name in names.items()}
    ).to_csv(out / "nav.csv")
