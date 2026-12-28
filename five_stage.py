import hashlib
import json
from pathlib import Path

import duckdb
import pandas as pd

from five_fetch import CODES, ROOT


def stage(year):
    path = ROOT / f"{year}.parquet"
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h.update(chunk)
    assert (
        h.hexdigest()
        == json.loads(Path("research/bars_sha256.json").read_text())[str(year)]
    )
    con = duckdb.connect(config={"threads": 4, "memory_limit": "2GB"})
    codes = pd.DataFrame({"code": CODES, "stock_code": [c[2:] for c in CODES]})
    con.register("universe", codes)
    con.execute(f"""copy (select code, datetime as ts,round(open::double,2) as open,round(high::double,2) as high,
      round(low::double,2) as low,round(close::double,2) as close,volume::double as volume,amount::double as amount
      from '{path}' inner join universe using(stock_code) order by code,ts)
      to '{ROOT}/sample{year}.parquet' (format parquet, row_group_size 12000)""")
    print(
        year,
        con.execute(
            f"select count(*),min(ts),max(ts),count(distinct code) from '{ROOT}/sample{year}.parquet'"
        ).fetchall(),
        flush=True,
    )
    con.close()


if __name__ == "__main__":
    import sys

    for y in sys.argv[1:] or range(2022, 2027):
        stage(y)
