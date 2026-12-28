import duckdb
import pandas as pd

from five_features import OUT, ROOT, YEARS


def audit():
    a = pd.concat([pd.read_csv(f) for f in (OUT / "checks").glob("*.csv")])
    assert a.code.nunique() == 600
    a["has_bars"] = a.n > 0
    cov = (
        a.groupby("calendar_date")[
            ["has_bars", "active", "present", "full", "n", "mismatch", "unknown"]
        ]
        .sum()
        .astype(int)
    )
    ref = pd.read_csv(ROOT / "sh603222_5.csv.gz")
    ref["ts"] = pd.to_datetime(ref.time.astype(str).str[:12], format="%Y%m%d%H%M")
    b = pd.concat(
        [
            pd.read_parquet(
                ROOT / f"sample{y}.parquet", filters=[("code", "=", "sh603222")]
            )
            for y in YEARS
        ]
    )
    c = ref.merge(b, on="ts", validate="1:1")
    err = (c.close_x - c.close_y).abs()
    print("spot check", len(c), sum(err > 0.001), err.max())
    for year in YEARS:
        count = duckdb.sql(
            f"select count(*) from '{ROOT}/sample{year}.parquet'"
        ).fetchone()[0]
        assert count == cov.at[year, "n"]
    cov.to_csv("research/five_coverage.csv")
    print(cov.to_string())
    prices = []
    for code in a.code.unique():
        d = pd.read_csv(ROOT / f"{code}_d.csv.gz", parse_dates=["date"])
        prices.append(d.assign(code=code)[["code", "date", "open"]])
    ref = pd.concat(prices)
    frame = duckdb.sql("""with raw as (select code,ts::date as date,arg_min(open,ts) as firstopen from 'data/five/sample*.parquet' group by 1,2)
        select year(raw.date) as yr,count(*) n, count_if(abs(raw.firstopen-ref.open)>.001) as diff,
        median(abs(raw.firstopen-ref.open)) as median_abs from raw join ref using(code,date) group by 1 order by 1""").df()
    print(frame)
    frame.to_csv("research/five_open.csv", index=False)


if __name__ == "__main__":
    audit()
