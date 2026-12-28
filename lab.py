"""Lunch snapshots and next-session execution research. No broker connection."""
import argparse
import csv
import random
from datetime import date, timedelta
from math import isfinite
from pathlib import Path
from statistics import mean

from sklearn.ensemble import GradientBoostingRegressor

FIELDS = 'date code main st prev last high low limit turnover volume_ratio entry exit_date exit'.split()
K = 5


def save(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def demo():
    rng = random.Random(42)
    day = date(2025, 1, 1)
    for _ in range(81):
        for i in range(30):
            last = rng.randint(1030, 1100)
            entry = last + rng.randint(-5, 5)
            yield dict(zip(FIELDS, [day.isoformat(), f'{i:06}', 1, int(i == 0),
                                    1000, last, rng.randint(last, 1100), 990, 1100,
                                    rng.uniform(1, 8), rng.uniform(.5, 4), entry,
                                    (day + timedelta(days=1)).isoformat(),
                                    entry + rng.randint(-40, 40)]))
        day += timedelta(days=1)


def parse(rows):
    days, seen = {}, set()
    for row in rows:
        d = date.fromisoformat(row['date'])
        code = row['code']
        if len(code) != 6 or not code.isdigit() or (d, code) in seen:
            raise ValueError(f'代码错误或重复 {d} {code}')
        seen.add((d, code))
        pool = days.setdefault(d, [])
        flags = str(row['main']), str(row['st'])
        if not set(flags) <= {'0', '1'}:
            raise ValueError('main/st 只能为 0 或 1')
        if flags != ('1', '0'):
            continue
        vals = [float(row[k]) for k in FIELDS[4:11]]
        p, last, high, low, cap, turn, vol = vals
        if not (all(map(isfinite, vals)) and p > 0 and 0 < low <= last <= high <= cap
                and min(turn, vol) >= 0):
            raise ValueError(f'行情异常 {d} {code}')
        if last * 100 < p * 105 - 1e-8 or last >= cap:
            continue
        x = [last/p-1, high/p-1, last/high-1, (high-low)/p, int(high == cap), turn, vol]
        end = y = None
        if any(row.get(k) for k in FIELDS[11:]):
            end = date.fromisoformat(row['exit_date'])
            a, b = float(row['entry']), float(row['exit'])
            if end <= d or not all(isfinite(v) and v > 0 for v in (a, b)):
                raise ValueError('成交日期或价格错误')
            y = b/a-1
        pool.append((code, x, end, y))
    return days


def evaluate(days, cost):
    history, picks, results = [], [], []
    for d, pool in sorted(days.items()):
        train = [r for r in history if r[2] and r[2] < d]
        history.extend(pool)
        if not pool:
            continue
        scores = [None] * len(pool)
        if len({r[2] for r in train}) >= 20:
            model = GradientBoostingRegressor(n_estimators=40, max_depth=2,
                                              learning_rate=.05, random_state=42)
            model.fit([r[1] for r in train], [r[3] for r in train])
            scores = model.predict([r[1] for r in pool])
        momentum = sorted(range(len(pool)), key=lambda i: (-pool[i][1][0], pool[i][0]))
        ready = scores[0] is not None
        order = sorted(momentum, key=lambda i: -scores[i]) if ready else momentum
        for rank, i in enumerate(order, 1):
            code, x, _, _ = pool[i]
            picks.append(dict(date=d, code=code, gain_pct=round(x[0]*100, 4),
                              touched=x[4], momentum_rank=momentum.index(i)+1,
                              model_rank=rank if ready else '', score= scores[i] if ready else ''))
        if ready and all(r[3] is not None for r in pool):
            def net(ids):
                return mean(pool[i][3] for i in ids) - cost / 10000
            results.append(dict(date=d, n=len(pool), gbdt=net(order[:K]),
                                momentum=net(momentum[:K]), pool=net(order)))
    return picks, results


def run(source, dest, cost):
    if source:
        with open(source, encoding='utf-8-sig', newline='') as f:
            days = parse(csv.DictReader(f))
    else:
        days = parse(demo())
    picks, results = evaluate(days, cost)
    save(dest/'ranking.csv', 'date code gain_pct touched momentum_rank model_rank score'.split(), picks)
    save(dest/'daily.csv', 'date n gbdt momentum pool'.split(), results)
    label = '合成数据 · 仅验证流程' if not source else '导入数据 · 未核验成交'
    print(label, len(picks), '个候选样本', len(results), '个可比较日期')
    cards = ''
    for key, name in [('gbdt','梯度提升 Top 5'), ('momentum','涨幅 Top 5'), ('pool','全部候选')]:
        value = format(mean(r[key] for r in results), '+.3%') if results else '暂无'
        cards += f'<article>{name}<strong>{value}</strong></article>'
        print(name, value)
    rows = ''.join(f"<tr><td>{r['date']}<td>{r['n']}<td>{r['gbdt']:+.2%}<td>{r['momentum']:+.2%}<td>{r['pool']:+.2%}" for r in reversed(results))
    (dest/'index.html').write_text(f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Huatai · 午间选股实验</title>
<style>body{{max-width:900px;margin:6vh auto;padding:16px;background:#f4f6fa;color:#162b40;font:16px system-ui;font-variant-numeric:tabular-nums}}
section{{display:flex;gap:12px;flex-wrap:wrap}}article{{background:white;padding:22px;flex:1;border-radius:14px}}
strong{{display:block;font-size:32px}}a,b{{color:#006960}}table{{width:100%;text-align:right;border-collapse:collapse}}td,th{{padding:10px 2px;border-bottom:1px solid #d4dde6}}td:first-child,th:first-child{{text-align:left}}</style>
<b>HUATAI / 01　{label}</b><h1>午间选股实验</h1>
<p>平均每期净收益 · {len(results)} 个可比较日期 · 每次往返假设成本 {cost:g} bp</p>
<section>{cards}</section><p><a href="ranking.csv">下载候选排名</a>　<a href="daily.csv">下载逐日结果</a></p>
<table><tr><th>信号日<th>候选<th>模型<th>涨幅<th>全池</tr>{rows}</table></html>""", encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', nargs='?')
    parser.add_argument('--cost', type=float, default=15)
    args = parser.parse_args()
    if not isfinite(args.cost) or args.cost < 0:
        parser.error('成本应为非负基点数')
    run(args.source, Path('out') / ('imported' if args.source else 'demo'), args.cost)
