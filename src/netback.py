import pandas as pd

from src import config as c


def netback(route, df, laden_days=None, canal_usd=None, boil_off_per_day=c.BOIL_OFF_PER_DAY,
            cargo_mmbtu=c.CARGO_MMBTU, port_days=c.PORT_DAYS, port_cost_usd=c.PORT_COST_USD,
            funding_rate=c.FUNDING_RATE, insurance_rate=c.INSURANCE_RATE):
    """Cost stack and netback, USD per loaded MMBtu; voyage and toll default to the route's."""
    if laden_days is None:
        laden_days = c.ROUTES[route]["laden_days"]
    if canal_usd is None:
        canal_usd = c.ROUTES[route]["canal_usd"]
    delivered = (1 - boil_off_per_day) ** laden_days
    days_on_hire = laden_days * c.ROUND_TRIP + port_days

    out = pd.DataFrame(index=df.index)
    out["dest_price"] = df["dest_settle"]
    out["boiloff"] = out["dest_price"] * (1 - delivered)
    # USD/day -> USD per loaded MMBtu
    out["freight"] = df["freight_settle"] * days_on_hire / cargo_mmbtu
    out["canal"] = canal_usd / cargo_mmbtu
    out["port"] = port_cost_usd / cargo_mmbtu
    out["working_capital"] = out["dest_price"] * funding_rate * laden_days / 365
    out["insurance"] = out["dest_price"] * insurance_rate
    out["netback"] = (out["dest_price"] - out["boiloff"] - out["freight"] - out["canal"]
                      - out["port"] - out["working_capital"] - out["insurance"])
    return out
