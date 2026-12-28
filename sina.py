"""Public rolling sample, current names only. Cache before analysing."""

import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path("data/sina15")
BASE = "https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
LIST = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"


def read(path, url, **kw):
    if path.exists():
        return json.loads(path.read_text())
    time.sleep(0.35)
    r = requests.get(url, params=kw, timeout=12)
    r.raise_for_status()
    rows = r.json()
    if not rows:
        raise ValueError("empty")
    path.write_text(json.dumps(rows))
    return rows


def bars(code):
    try:
        read(ROOT / f"{code}.json", BASE, symbol=code, scale=15, ma="no", datalen=1970)
    except (ValueError, requests.RequestException) as e:
        print(code, e, flush=True)


def draw():
    codes = set()
    for i in range(4, 55):
        page = read(
            ROOT / f"page{i}.json",
            LIST,
            page=i,
            num=100,
            sort="symbol",
            asc=1,
            node="hs_a",
        )
        codes.update(
            x["symbol"]
            for x in page
            if x["symbol"].startswith(("sh60", "sz00"))
            and "ST" not in x["name"].upper()
            and "退" not in x["name"]
        )
        if page[-1]["symbol"].startswith("sz30"):
            break
    codes = sorted(codes)
    random.Random(42).shuffle(codes)
    return codes[:600]


if __name__ == "__main__":
    import sys

    ROOT.mkdir(exist_ok=True, parents=True)
    codes = (
        draw()
        if "--redraw" in sys.argv
        else Path("research/sample.txt").read_text().split()
    )
    (ROOT / "codes.txt").write_text("\n".join(codes[:600]))
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(bars, codes[:600]))
