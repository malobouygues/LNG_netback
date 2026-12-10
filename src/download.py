import io
import os
import re
import subprocess
import time

import pandas as pd
from tvDatafeed import Interval, TvDatafeed

from src import config as c

SYMBOLS = {"JKM": "JKM", "NWM": "NWM", "BLNG2": "BG2", "BLNG3": "BG3"}
FOLDERS = {"JKM": "lng", "NWM": "lng", "BLNG2": "freight", "BLNG3": "freight"}
EXCHANGE = "NYMEX"
DOE = "https://www.energy.gov/hgeo/articles/natural-gas-imports-and-exports-monthly-"
MONTHS_BACK = 12
MONTHS_AHEAD = 4
BARS = 100


def get(tv, symbol, exchange):
    for _ in range(3):
        bars = tv.get_hist(symbol=symbol, exchange=exchange, interval=Interval.in_daily,
                           n_bars=BARS)
        if bars is not None and not bars.empty:
            return bars


def save(bars, path):
    """Append the new settles to the contract's file; a date already on file keeps its first print."""
    # bars are stamped at the open, the evening before: +6h
    new = bars["close"]
    new.index = (new.index + pd.Timedelta(hours=6)).normalize()
    if path.exists():
        old = pd.read_csv(path, header=None, index_col=0, parse_dates=True)[1]
        again = new.reindex(old.index)
        changed = again.notna() & (again != old)
        if changed.any():
            print(f"{path.stem}: {changed.sum()} settles differ from the file, first print kept")
        new = pd.concat([old, new[~new.index.isin(old.index)]])
    new = new.sort_index()
    new.to_csv(path, header=False, date_format="%Y-%m-%d")


def doe():
    """Every US LNG cargo since 2016, from DOE's Natural Gas Imports and Exports Monthly."""
    # energy.gov refuses urllib; the workbook link is read off the year's page
    curl = ["curl", "-sS", "-L", "--retry", "3", "--max-time", "300", "-A", "Mozilla/5.0"]
    year = pd.Timestamp.now().year
    page = subprocess.run(curl + [DOE + str(year)], capture_output=True, check=True).stdout
    href = re.search(r'href="([^"]*LNG%20Exports%20and%20Re-Exports%20Details[^"]*\.xlsx)"',
                     page.decode("utf-8", "ignore")).group(1)
    book = subprocess.run(curl + ["https://www.energy.gov" + href], capture_output=True,
                          check=True).stdout
    cargoes = pd.read_excel(io.BytesIO(book), sheet_name="By Vessel and ISO Container")
    (c.DATA / "flows").mkdir(exist_ok=True)
    cargoes.to_csv(c.DATA / "flows" / "doe_lng_cargoes.csv", index=False, date_format="%Y-%m-%d")
    print(f"DOE: {len(cargoes)} cargoes to {cargoes['Arrival/Departure Date'].max():%Y-%m-%d}")


def main():
    doe()
    os.environ["TZ"] = "UTC"  # tvDatafeed stamps in local time
    time.tzset()
    tv = TvDatafeed()
    now = pd.Timestamp.now().to_period("M")
    for product in SYMBOLS:
        for month in pd.period_range(now - MONTHS_BACK, now + MONTHS_AHEAD, freq="M"):
            code = f"{c.MONTH_CODES[month.month - 1]}{month.year}"
            bars = get(tv, SYMBOLS[product] + code, EXCHANGE)
            if bars is None:
                print(f"{product}{code}: nothing returned, skipped")
                continue
            save(bars, c.DATA / FOLDERS[product] / f"{product}{code}.csv")
            print(f"{product}{code}: {len(bars)} rows")


if __name__ == "__main__":
    main()
