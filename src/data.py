import pandas as pd

from src import config as c, sql


def to_utc(dates, tz, time):
    """The local wall-clock time on each date, as a UTC instant."""
    local = dates + pd.Timedelta(time)
    return local.dt.tz_localize(tz).dt.tz_convert("UTC")


def futures(product):
    """One product's settles, every contract, stamped with the instant each became readable."""
    df = sql.query(f"SELECT contract, delivery_month, trade_date, settle FROM futures "
                   f"WHERE product = '{product}' ORDER BY delivery_month, trade_date")
    df["settle_utc"] = to_utc(df["trade_date"], c.CLOSE_TZ[product], c.CLOSE_TIME[product])
    return df


def align(route):
    """Destination and freight legs of one route on each trade date, as of the New York close."""
    r = c.ROUTES[route]
    dest = futures(r["price"])
    freight = futures(r["freight"])

    df = dest[["trade_date"]].drop_duplicates()
    df = df.sort_values("trade_date", ignore_index=True)
    df["asof_utc"] = to_utc(df["trade_date"], c.ASOF_TZ, c.ASOF_TIME)

    month = (df["trade_date"] - pd.Timedelta(days=c.ROLL_DAY - 1)).dt.to_period("M") + 3
    df["loading_month"] = month.dt.to_timestamp()
    df["delivery_month"] = (month + r["delivery_lag"]).dt.to_timestamp()

    dest = dest.add_prefix("dest_").sort_values("dest_settle_utc")
    df = pd.merge_asof(df, dest, left_on="asof_utc", right_on="dest_settle_utc",
                       left_by="delivery_month", right_by="dest_delivery_month",
                       direction="backward", tolerance=pd.Timedelta(c.TOLERANCE))
    freight = freight.add_prefix("freight_").sort_values("freight_settle_utc")
    df = pd.merge_asof(df, freight, left_on="asof_utc", right_on="freight_settle_utc",
                       left_by="loading_month", right_by="freight_delivery_month",
                       direction="backward", tolerance=pd.Timedelta(c.TOLERANCE))

    df = df.dropna()
    df = df.drop(columns=["dest_delivery_month", "freight_delivery_month"])
    oldest_leg = df[["dest_trade_date", "freight_trade_date"]].min(axis=1)
    df["staleness_days"] = (df["trade_date"] - oldest_leg).dt.days
    return df.set_index("trade_date")


def dataset(route):
    df = sql.query(f"SELECT * EXCLUDE (route) FROM panel WHERE route = '{route}' "
                   f"ORDER BY trade_date")
    return df.set_index("trade_date")


def flows():
    """Gulf coast LNG exports by month and region, Bcf, and Asia's share of Asia plus Europe."""
    df = sql.query("SELECT date_trunc('month', departure_date) AS month, region, "
                   "SUM(mmcf) / 1000 AS bcf FROM cargoes GROUP BY 1, 2 ORDER BY 1, 2")
    df = df.pivot(index="month", columns="region", values="bcf").fillna(0)
    df.columns.name = None
    df["asia_share"] = 100 * df["asia"] / (df["asia"] + df["europe"])
    return df


def build():
    sql.write("flows", flows().reset_index())
    frames = []
    for route in c.ROUTES:
        df = align(route).reset_index()
        df.insert(0, "route", route)
        frames.append(df)
    sql.write("panel", pd.concat(frames, ignore_index=True))
    return sql.query("SELECT route, COUNT(*) AS trade_dates, MIN(trade_date) AS first, "
                     "MAX(trade_date) AS last FROM panel GROUP BY 1 ORDER BY 1")


if __name__ == "__main__":
    print(build())
