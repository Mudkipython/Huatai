"""Frozen random sample from early 2025, no broker credentials."""

import random
import time
from pathlib import Path

import baostock as bs

ROOT = Path("data/bs25")
START, END = "2025-01-02", "2025-12-31"


def get(q):
    if q.error_code != "0":
        raise RuntimeError(q.error_msg)
    import pandas as pd

    rows = []
    while q.next():
        rows.append(q.get_row_data())
    df = pd.DataFrame(rows, columns=q.fields)
    if q.error_code != "0" or df.empty:
        raise RuntimeError(q.error_msg or "empty response")
    return df


def download(codes):
    if bs.login().error_code != "0":
        raise RuntimeError("BaoStock login")
    try:
        if not codes:
            universe = ROOT / "initial.csv"
            if not universe.exists():
                get(bs.query_all_stock(day=START)).to_csv(universe, index=False)
            import pandas as pd

            u = pd.read_csv(universe)
            codes = sorted(c for c in u.code if c.startswith(("sh.60", "sz.00")))
            random.Random(42).shuffle(codes)
            codes = codes[:300]
            (ROOT / "codes.txt").write_text("\n".join(codes))
        for i, code in enumerate(codes):
            for freq, fields in [
                ("d", "date,preclose,close,turn,tradestatus,isST"),
                ("5", "date,time,open,high,low,close,volume,amount"),
            ]:
                path = ROOT / f"{code}.{freq}.csv.gz"
                if path.exists():
                    continue
                t = time.monotonic()
                try:
                    df = get(
                        bs.query_history_k_data_plus(
                            code,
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
                    print(
                        i,
                        code,
                        freq,
                        len(df),
                        round(time.monotonic() - t, 2),
                        flush=True,
                    )
                except (RuntimeError, ValueError, OSError) as e:
                    print(code, freq, e, flush=True)
                    break
    finally:
        bs.logout()


if __name__ == "__main__":
    import sys

    ROOT.mkdir(parents=True, exist_ok=True)
    download(sys.argv[1:])
