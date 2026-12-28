"""Cache BaoStock daily references and 5m unadjusted candles."""

import socket
from pathlib import Path

import baostock as bs

from fetch_bars import get

ROOT = Path("data/five")
CODES = Path("research/sample.txt").read_text().split()
START = "2022-01-01"
END = "2026-12-25"


def fetch(key):
    path = ROOT / f"{key}.csv.gz"
    if path.exists():
        return
    if key.startswith("industry"):
        df = get(bs.query_stock_industry(date=key[8:]))
    elif key == "calendar":
        df = get(bs.query_trade_dates(start_date=START, end_date=END))
    else:
        c, freq = key.split("_")
        fields = (
            "date,preclose,close,tradestatus,isST,high,low,open"
            if freq == "d"
            else "date,time,open,high,low,close,volume,amount"
        )
        df = get(
            bs.query_history_k_data_plus(
                c[:2] + "." + c[2:],
                fields,
                start_date=START,
                end_date=END,
                frequency=freq,
                adjustflag="3",
            )
        )
    tmp = path.with_suffix(".tmp")
    df.to_csv(tmp, index=False, compression="gzip")
    tmp.replace(path)
    print(key, len(df), flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    socket.setdefaulttimeout(60)
    archived = set(Path("research/five_archive.txt").read_text().split())
    jobs = ["calendar"] + [f"industry{y}-01-01" for y in range(2022, 2027)]
    jobs += [c + "_d" for c in CODES if c not in archived] + ["sh603222_5"]
    if bs.login().error_code != "0":
        raise RuntimeError("login failed")
    try:
        for key in jobs:
            fetch(key)
    finally:
        bs.logout()
