"""Draw local and GitHub preview from aggregated daily results."""

from pathlib import Path

import pandas as pd

root = Path(__file__).parent
df = pd.read_csv(root / "daily.csv", index_col="date")
parts = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="460" viewBox="0 0 900 460"><rect width="100%" height="100%" fill="#f6f8fb"/><g font-family="sans-serif" font-size="14" fill="#172e48">',
    '<text x="48" y="42" font-size="23" font-weight="bold">午间选股  /  累计净收益</text>',
    f'<text x="850" y="42" text-anchor="end">{df.index[0]} — {df.index[-1]}　往返 15 bp</text>',
]
nav = (1 + df[["pool", "gain", "base", "tech"]]).cumprod() - 1
lo = int(min(0, nav.min().min()) * 20) - 1
hi = int(max(0, nav.max().max()) * 20) + 1


def y(r):
    return 112 + (hi - 20 * r) * 290 / (hi - lo)


def x(i):
    return 80 + 770 * i / len(nav)


for j in range(lo, hi + 1):
    pos = y(j / 20)
    color = "#95a5b3" if j == 0 else "#dde5ee"
    parts.append(
        f'<path d="M80 {pos}H850" stroke="{color}"/><text x="68" y="{pos + 5}" text-anchor="end">{5 * j}%</text>'
    )
for i in range(1, len(nav) + 1, 12):
    parts.append(
        f'<text x="{x(i)}" y="430" text-anchor="middle">{nav.index[i - 1][5:]}</text>'
    )
for j, (col, name, color) in enumerate(
    zip(
        nav,
        ["全池", "涨幅前五", "基础模型", "加八类指标"],
        ["#758493", "#d37a15", "#2563cb", "#02836c"],
    )
):
    pts = " ".join(f"{x(i):.2f},{y(v):.2f}" for i, v in enumerate([0, *nav[col]]))
    parts.append(
        f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.4"/><text x="{80 + j * 195}" y="83" fill="{color}" font-weight="bold">● {name} {nav[col].iloc[-1]:+.2%}</text>'
    )
(root / "returns.svg").write_text("".join(parts) + "</g></svg>")
