"""Point-in-time board membership from archived symbol-days, not today's list."""

import hashlib
import json
from pathlib import Path

import duckdb

ROOT = Path("out/board")
ROOT.mkdir(parents=True, exist_ok=True)


def stage():
    c = duckdb.connect(config={"threads": 4, "memory_limit": "3GB"})
    hashes = json.loads(Path("research/bars_sha256.json").read_text())
    for year in range(2022, 2027):
        src = Path(f"data/five/{year}.parquet")
        h = hashlib.sha256()
        with src.open("rb") as f:
            for block in iter(lambda: f.read(1 << 22), b""):
                h.update(block)
        assert h.hexdigest() == hashes[str(year)]
        path = ROOT / f"board{year}.parquet"
        c.execute(f"""copy (select stock_code code,date,datetime ts,round(open::double,2) o,
        round(high::double,2) h, round(low::double,2) l,round(close::double,2) px,
        volume v, amount amt from '{src}' where regexp_full_match(stock_code,'(60|00)[0-9]{{4}}'))
        to '{path}' (format parquet)""")
        print(
            year,
            c.sql(
                f"select count(*),count(distinct code),min(date),max(date) from '{path}'"
            ).fetchall(),
            flush=True,
        )
    c.execute("""copy (with d as (
    select stock_code, date::date as dt, round(open::double,2) op, round(close::double,2) px,volume
    from 'data/five/ref.parquet' where date>='2021-01-01' and regexp_full_match(stock_code,'(60|00)[0-9]{4}')),
    f as (select * from 'data/five/adj_factor.parquet'),
    b as (select d.*,v.is_st,coalesce(f.back_factor,1) factor
    from d asof left join f on d.stock_code=f.stock_code and d.dt>=f.ex_date
    left join 'data/five/valuation.parquet' v on d.stock_code=v.stock_code and d.dt=v.date),
    a as (select stock_code code,dt,op,px,volume,is_st,factor,
    round(lag(px*factor) over w/factor+0.00000001,2) prev,
    lag(px*factor) over w/lag(px*factor,6) over w-1 mom,
    avg(volume) over (partition by stock_code order by dt rows between 20 preceding and 1 preceding) adv,
    row_number() over w age
    from b window w as (partition by stock_code order by dt))
    select * from a where dt between '2022-01-01' and '2026-12-25')
    to 'out/board/daily.parquet' (format parquet)""")
    print(
        c.sql(
            "select count(*),count(distinct (code,dt)),count(distinct code),sum(is_st),count(is_st) from 'out/board/daily.parquet'"
        ).fetchall()
    )


if __name__ == "__main__":
    stage()


def dates_index():
    import pandas as pd

    return pd.DatetimeIndex(Path("research/board_dates.txt").read_text().split())
