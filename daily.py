from pathlib import Path

import baostock as bs

from sina import ROOT

DAILY = Path("data/daily")


def download():
    DAILY.mkdir(parents=True, exist_ok=True)
    if bs.login().error_code != "0":
        raise RuntimeError("login failed")
    try:
        for code in (ROOT / "codes.txt").read_text().split():
            path = DAILY / f"{code}.csv"
            if path.exists():
                continue
            q = bs.query_history_k_data_plus(
                code[:2] + "." + code[2:],
                "date,preclose,close,volume,turn,tradestatus,isST",
                start_date="2026-06-30",
                end_date="2026-12-25",
                frequency="d",
                adjustflag="3",
            )
            if q.error_code != "0":
                print(code, q.error_msg, flush=True)
                continue
            df = q.get_data()
            if not df.empty:
                df.to_csv(path, index=False)
    finally:
        bs.logout()


if __name__ == "__main__":
    download()
