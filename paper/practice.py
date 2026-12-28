"""Separate, untested intraday paper screen."""
import json
from pathlib import Path
from paper.scan import fresh, now, quotes


def active(dt):
    t = dt.strftime('%H:%M')
    return dt.weekday() < 5 and ('09:50' <= t < '11:30' or '13:00' <= t < '14:55')


def eligible(code, q, stamp):
    return (code.startswith(('sh60', 'sz00')) and fresh(q, stamp)
            and not any(t in q['name'].upper() for t in ('ST', '退', 'N', 'C'))
            and abs(q['cap'] - 1.1*q['prev']) <= .006
            and q['prev']*1.05-1e-8 <= q['last'] < q['cap']
            and q['last'] <= q['high'] <= q['cap'])


def screen():
    if not ("09:30" <= now().strftime("%H:%M") <= "11:33" or "13:00" <= now().strftime("%H:%M") <= "15:06"):
        return
    codes = Path('research/sample.txt').read_text().split()
    codes = sorted(set(codes + Path('paper/watch.txt').read_text().split()))
    data = quotes(codes)
    stamp = now()
    valid = {c:q for c,q in data.items() if c in codes and fresh(q,stamp)}
    ranked = sorted((c for c,q in valid.items() if eligible(c,q,stamp)),
                    key=lambda c: (-valid[c]['last']/valid[c]['prev'],c))
    result = dict(asof=stamp.isoformat(),coverage=len(valid),total=len(codes),codes=ranked)
    tmp = Path('state/practice.tmp')
    tmp.write_text(json.dumps(result))
    tmp.replace('state/practice.json')
    print(stamp,len(valid),len(ranked))
    from paper.publish import publish, URL
    prices = {c[2:]:[q['last'],q['prev'],q['at']] for c,q in data.items()
              if c in codes and q['prev'] > 0 and q['last'] > 0 and len(q['at']) == 14 and q['at'].isdigit()}
    if len(prices) < len(codes)*.95:
        return
    payload = json.dumps(dict(prices=prices,asof=stamp.isoformat()),allow_nan=False).encode()
    tmp = Path('state/prices.tmp')
    tmp.write_bytes(payload)
    tmp.replace('state/prices.json')
    publish(URL.replace('/today','/quotes'),payload)


def practice(stamp):
    result = dict(date=stamp.date().isoformat(),mode='practice',state='stale',pick=None)
    path = Path('state/practice.json')
    if not path.exists() or not active(stamp):
        return result
    snapshot = json.loads(path.read_text())
    age = (stamp-stamp.fromisoformat(snapshot['asof'])).total_seconds()
    codes = snapshot.pop('codes')
    result.update(snapshot,count=len(codes))
    if not 0 <= age <= 240 or snapshot['coverage'] < snapshot['total']*.95:
        return result
    if not codes:
        return dict(result,state='none')
    return shortlist(result, codes)


def shortlist(result, codes, scores=None):
    # One quote request. Limit the encrypted payload to ten rows.
    batch = codes[:60]
    data = quotes(batch)
    current = now()
    morning = scores is not None
    t = current.strftime('%H:%M')
    if not (('09:45' <= t < '09:50') if morning else active(current)):
        return dict(result, state='expired', pick=None, picks=[])
    rows = []
    for code in batch:
        q = data.get(code)
        if not q or not fresh(q, current) or not 0 < q['last'] < q['cap']:
            continue
        if not morning and not eligible(code, q, current):
            continue
        row = dict(code=code[2:], name=q['name'], touched=q['high'] >= q['cap'],
                   price=q['last'], quote=q['at'], cap=q['cap'], high=q['high'],
                   gain=round(100*(q['last']/q['prev']-1), 4),
                   gap=round(100*(q['cap']/q['last']-1), 4),
                   pullback=round(100*(q['last']/q['high']-1), 4),
                   source='LightGBM V0' if morning else '涨幅规则')
        if morning:
            row['score'] = round(scores[code], 6)
        rows.append(row)
    rows.sort(key=lambda x: (-x.get('score', x['gain']), x['code']))
    return dict(result, state='ready' if rows else 'blocked', reviewed=len(batch),
                picks=rows[:10], pick=rows[0] if rows else None)


if __name__ == '__main__':
    screen()
