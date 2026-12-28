"""Same information cutoff for all resolutions. All prices in CNY."""

import duckdb
import pandas as pd

from board_stage import dates_index as calendar


def build():
    con = duckdb.connect(config={"threads": 4, "memory_limit": "3GB"})
    dates = calendar()
    cal = pd.DataFrame({"dt": dates, "next_day": dates.to_series().shift(-1).values})
    con.register("cal", cal)
    con.execute(
        """create table d as select *,floor(prev*110+0.500001)/100 cap from 'out/board/daily.parquet'"""
    )
    assert con.sql("select count(*)=count(distinct(code,dt)) from d").fetchone()[0]
    print(
        "unique",
        con.sql(
            "select count(distinct code) from 'out/board/board*.parquet'"
        ).fetchone(),
    )
    audit = []
    for year in range(2022, 2027):
        con.execute(
            f"""create or replace view b as select *,hour(ts)*60+minute(ts) t from 'out/board/board{year}.parquet'"""
        )
        info = con.sql("""with a as (select code,date dt,count(*) n from b group by all)
        select count(distinct code) symbols,sum(n) bars,sum(n=48) full_days,
        sum(is_st is null) missing_daily_days,count(distinct code) filter(where is_st is null) missing_symbols,
        sum(is_st) st_days from a left join d using(code,dt)""").df()
        info["year"] = year
        audit.append(info)
        print(info.to_string(index=False), flush=True)
        for t in [585, 600, 870]:
            n = (t - 570 - (90 if t > 720 else 0)) // 5
            windows = [5, 15] + ([30] if n >= 6 else []) + ([60] if n >= 12 else [])
            cols = []
            for k in windows:
                for agg, key in [
                    ("arg_min(o,t)", "open"),
                    ("max(h)", "hi"),
                    ("min(l)", "lo"),
                    ("sum(v)", "vol"),
                    ("sum(amt)", "amount"),
                    ("sum(pow(ln(px/o),2))", "rv"),
                ]:
                    cols.append(f"{agg} filter(where t>{t - k}) as {key}{k}")
            sql = f"""copy (with snap as (
            select code,date dt,px lastpx, v from b where t={t} and v>0),
            universe as (select s.*,d.prev,d.cap,d.adv,d.mom,d.factor,d.px final,
            s.lastpx/d.prev-1 gain from snap s join d using(code,dt)
            where not d.is_st and d.age>20 and d.prev>0),
            breadth as (select dt,avg(gain) market,avg((gain>0)::int) breadth,avg((lastpx=cap)::int) pinned from universe group by dt),
            candidates as (select * from universe where gain>=0.05-1e-9 and lastpx<cap),
            hist as (select b.code,b.date dt,arg_min(o,t) dayopen,max(h) dayhigh,min(l) daylow,
              sum(v) dayvol,sum(amt) turnover,arg_max(px,t) filter(where t<=600) firstclose,
              {",".join(cols)}
              from b semi join candidates e on b.code=e.code and b.date=e.dt where t<={t}
              group by b.code,b.date having count(distinct t)={n} and count(*)={n} and min(o)>0),
            fills as (select code,date dt,o,v from b where t={t + 10})
            select e.*,hist.* exclude(code,dt),breadth.* exclude(dt),cal.next_day,
            case when f.o>0 and f.o<e.cap and f.v>0 then f.o end entry,
            case when nx.volume>0 and nx.op>0 then nx.op*nx.factor/e.factor end exit_px,
            nx.op<=floor(nx.prev*90+0.500001)/100 as is_locked,
            nx.factor<>e.factor as corporate
            from candidates e join hist using(code,dt) join breadth using(dt)
            join cal using(dt) left join fills f using(code,dt)
            left join d nx on nx.code=e.code and nx.dt=cal.next_day
            where next_day is not null and dayhigh<=e.cap)
            to 'out/board/p{t}_{year}.parquet' (format parquet)"""
            con.execute(sql)
    pd.concat(audit).to_csv("research/board_coverage.csv", index=False)


if __name__ == "__main__":
    build()
