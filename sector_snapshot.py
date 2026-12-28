"""Freeze historical sector tags before the first training window."""

from pathlib import Path

import baostock as bs
import pandas as pd

if __name__ == "__main__":
    path = Path("data/industry.csv")
    if not path.exists():
        assert bs.login().error_code == "0"
        try:
            q = bs.query_stock_industry(date="2026-06-30")
            rows = []
            while q.next():
                rows.append(q.get_row_data())
            print(q.error_msg, len(rows), rows[:1])
            if rows and q.error_code == "0":
                pd.DataFrame(rows, columns=q.fields).to_csv(path, index=False)
        finally:
            bs.logout()
