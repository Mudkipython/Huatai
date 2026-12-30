"""Daily sorted exchange symbol snapshot, independently checked against feed count."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from sina import LIST

FILE = Path('state/universe.json')


def fetch(page):
    with requests.Session() as client:
        client.mount('https://', HTTPAdapter(max_retries=Retry(total=4,backoff_factor=.5,status_forcelist=[500,502,503,504])))
        r = client.get(LIST, params=dict(page=page,num=100,sort="symbol",asc=1,node="hs_a"),timeout=10)
        r.raise_for_status()
        return [row['symbol'] for row in r.json()]


def refresh():
    url = LIST.replace('getHQNodeData','getHQNodeStockCount')
    total = int(requests.get(url,params=dict(node='hs_a'),timeout=10).json())
    if not 4000 <= total <= 9000:
        raise ValueError(total)
    with ThreadPoolExecutor(4) as pool:
        symbols = [s for page in pool.map(fetch,range(1,(total+99)//100+1)) for s in page]
    codes = sorted(s for s in symbols if re.fullmatch(r'(sh60|sz00)[0-9]{4}',s))
    if len(set(symbols)) != total or len(symbols)!=total or len(codes)<2600:
        raise ValueError((total,len(symbols),len(set(symbols)),len(codes)))
    date = datetime.now(ZoneInfo('Asia/Shanghai')).date().isoformat()
    import os
    tmp = FILE.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(dict(date=date,codes=codes)))
    tmp.replace(FILE)
    print(date,total,len(codes))


def universe():
    d=json.loads(FILE.read_text())
    if d['date'] != datetime.now(ZoneInfo('Asia/Shanghai')).date().isoformat():
        raise ValueError('expired universe')
    return d['codes']


def ensure():
    try:
        universe()
    except (FileNotFoundError, KeyError, ValueError):
        refresh()


if __name__ == '__main__':
    import sys
    ensure() if '--ensure' in sys.argv else refresh()
