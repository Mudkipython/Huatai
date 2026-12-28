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
    if not active(now()):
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
    data = quotes(codes[:5])
    current = now()
    for code in codes[:5]:
        q = data.get(code)
        if q and active(current) and eligible(code,q,current):
            return dict(result,state='ready',pick=dict(code=code[2:],name=q['name'],
                        touched=q['high'] >= q['cap'],price=q['last'],quote=q['at'],gain=100*(q['last']/q['prev']-1)))
    return dict(result,state='blocked')


if __name__ == '__main__':
    screen()
