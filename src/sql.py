from datetime import datetime, timezone

import duckdb

from src import config as c


def query(sql):
    with duckdb.connect(c.DB, read_only=True) as con:
        con.execute("SET TimeZone = 'UTC'")
        return con.sql(sql).df()


def write(table, df):
    with duckdb.connect(c.DB) as con:
        con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM df")


def build():
    with duckdb.connect(c.DB) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS raw_settles (
                file VARCHAR,            -- folder and file name under data/
                trade_date DATE,
                settle DOUBLE,
                ingested_at TIMESTAMP,   -- UTC, when the file was last downloaded
                PRIMARY KEY (file, trade_date)
            )""")
        before = con.execute("SELECT COUNT(*) FROM raw_settles").fetchone()[0]
        for path in sorted(c.DATA.glob("lng/*.csv")) + sorted(c.DATA.glob("freight/*.csv")):
            ingested_at = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            ingested_at = ingested_at.replace(tzinfo=None, microsecond=0)
            con.execute(f"""
                INSERT INTO raw_settles
                SELECT ?, trade_date, settle, ?
                FROM read_csv('{path}', header = false,
                              columns = {{'trade_date': 'DATE', 'settle': 'DOUBLE'}})
                ON CONFLICT DO NOTHING""", [f"{path.parent.name}/{path.name}", ingested_at])
        after = con.execute("SELECT COUNT(*) FROM raw_settles").fetchone()[0]
        print(f"{after - before:,} rows added to raw_settles, {after:,} in total")

        # JKMH2025 -> JKM, March 2025
        con.execute(f"""
            CREATE OR REPLACE VIEW futures AS
            SELECT left(contract, length(contract) - 5) AS product, contract,
                   make_date(right(contract, 4)::INTEGER,
                             strpos('{c.MONTH_CODES}', contract[-5]), 1) AS delivery_month,
                   trade_date, settle,
                   CASE WHEN contract LIKE 'BLNG%' THEN 'USD/day' ELSE 'USD/MMBtu' END AS unit
            FROM (SELECT parse_filename(file, true) AS contract, trade_date, settle
                  FROM raw_settles)""")

        path = c.DATA / "flows" / "doe_lng_cargoes.csv"
        ingested_at = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        ingested_at = ingested_at.replace(tzinfo=None, microsecond=0)
        con.execute(f"CREATE OR REPLACE TABLE raw_cargoes AS "
                    f"SELECT *, ? AS ingested_at FROM read_csv('{path}')", [ingested_at])
        # US gas, by ship, from Louisiana or Texas
        con.execute(f"""
            CREATE OR REPLACE VIEW cargoes AS
            SELECT "Arrival/Departure Date" AS departure_date, "Tanker" AS tanker,
                   "Point of Entry or Exit" AS terminal, "Docket Term" AS term,
                   "Country" AS country,
                   CASE WHEN "Country" IN {tuple(c.ASIA)} THEN 'asia'
                        WHEN "Country" IN {tuple(c.EUROPE)} THEN 'europe'
                        ELSE 'other' END AS region,
                   "Volume (MMCF)" AS mmcf
            FROM raw_cargoes
            WHERE "Activity" = 'Exports' AND "Mode of Transport" = 'Vessel'
              AND ("Point of Entry or Exit" LIKE '%, LA' OR "Point of Entry or Exit" LIKE '%, TX')
              AND "Arrival/Departure Date" IS NOT NULL""")
        print(f"{con.execute('SELECT COUNT(*) FROM raw_cargoes').fetchone()[0]:,} rows in raw_cargoes")


if __name__ == "__main__":
    build()
    print(query("SELECT product, unit, COUNT(DISTINCT contract) AS contracts, "
                "MIN(trade_date) AS first, MAX(trade_date) AS last, COUNT(*) AS settles "
                "FROM futures GROUP BY 1, 2 ORDER BY 1"))
