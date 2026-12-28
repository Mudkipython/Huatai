from pathlib import Path

import duckdb
import pandas as pd

from board_stage import dates_index

ROOT = Path("out/six")
ROOT.mkdir(exist_ok=True, parents=True)
if __name__ == "__main__":
    c = duckdb.connect(
        config={"threads": 2, "memory_limit": "5GB", "preserve_insertion_order": False}
    )
    cal = pd.DataFrame({"dt": dates_index()})
    cal["nxt"] = cal.dt.shift(-1)
    c.register("cal", cal)
    c.execute(
        """create table d as select *,floor(prev*110+.500001)/100 cap from 'out/board/daily.parquet'"""
    )
    c.execute(
        """copy (select b.code,b.date dt,b.o sell,d.factor sf from 'out/board/board*.parquet' b join d on d.code=b.code and d.dt=b.date where cast(ts as time)='09:40:00' and v>0 and o>floor(prev*90+.500001)/100) to 'out/six/exits.parquet' (format parquet)"""
    )
    for y in range(2022, 2027):
        sec = pd.read_csv(f"data/five/industry{y}-01-01.csv.gz")
        assert sec.updateDate.max() <= f"{y}-01-01"
        sec["code"] = sec.code.str[3:]
        sec = sec[["code", "industry"]].drop_duplicates("code")
        c.register("sec", sec)
        for t in [600, 870]:
            n = 6 if t == 600 else 42
            c.execute(f"""copy (with b as not materialized (select *,hour(ts)*60+minute(ts) m from 'out/board/board{y}.parquet' where hour(ts)*60+minute(ts)<={t + 10}),
        a as (select code,date dt,arg_min(o,m) filter(m<={t}) as opening,
        max(h) filter(m<={t}) as high,min(l) filter(m<={t}) as low,
        sum(v) filter(m<={t}) as vol,max(px) filter(m={t} and v>0) as lastpx,
        max(o) filter(m={t + 10} and v>0) as buy from b group by all
        having count(m) filter(m<={t})={n})
        select a.*,d.prev,d.cap,d.adv,d.mom,d.factor,d.px as final,sec.industry,cal.nxt,e.sell,e.sf
        from a join d using(code,dt) join cal using(dt) left join sec using(code)
        left join 'out/six/exits.parquet' e on e.code=a.code and e.dt=cal.nxt
        where not d.is_st and d.age>20 and d.prev>0 and d.adv>0 and a.lastpx>0 and a.high<=d.cap and a.low>0 and cal.nxt is not null)
        to 'out/six/b{t}_{y}.parquet' (format parquet)""")
            print(y, t, flush=True)
