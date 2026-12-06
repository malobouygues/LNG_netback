"""Paths, the contract naming convention, when each market's print becomes readable, and every
physical and financial assumption behind the voyage, each with its unit and its source."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DB = DATA / "lng.duckdb"

MONTH_CODES = "FGHJKMNQUVXZ"  # JKMH2025 = March 2025

# local close of each print, converted to UTC
CLOSE = {"JKM": ("Asia/Singapore", "16:30:00"),
         "NWM": ("Europe/London", "16:30:00"),
         "BLNG2": ("Europe/London", "16:00:00"),
         "BLNG3": ("Europe/London", "16:00:00")}

# each row is anchored at the NY close
ASOF = ("America/New_York", "17:00:00")

TOLERANCE = "5D"

# Platts window 16th of M-2 to 15th of M-1: M+2 up to the 15th, M+3 from the 16th
ROLL_DAY = 16

# Baltic LNGC174, circular 35/23; cargo = DOE median since Nov 2024
CARGO_MMBTU = 3_700_000
BOIL_OFF_PER_DAY = 0.00085   # per laden day
ROUND_TRIP = 2               # BLNG rates are round trip
PORT_DAYS = 3                # Platts LNG guide, June 2026
PORT_COST_USD = 200_000

FUNDING_RATE = 0.05      # Glencore, 2 Oct 2026
INSURANCE_RATE = 0.0009  # IUMI / WTO, 2025

# ACP tariff 2025: 300,000 + 2.05/m3 laden, ballast at 85%
PANAMA_USD = 1.85 * (300_000 + 2.05 * 174_000)

# FOB cost is the same on every route: it cancels in the arb
ROUTES = {
    "tokyo_panama": {"price": "JKM", "freight": "BLNG3", "delivery_lag": 1,
                     "laden_days": 25, "canal_usd": PANAMA_USD},  # BLNG3's 53-day round voyage
    "tokyo_cape": {"price": "JKM", "freight": "BLNG3", "delivery_lag": 2,  # mid-M + 45 days
                   "laden_days": 45, "canal_usd": 0},  # 9 cargoes in 10 in 2025-26
    "rotterdam": {"price": "NWM", "freight": "BLNG2", "delivery_lag": 0,
                  "laden_days": 12.5, "canal_usd": 0},  # BLNG2's 28-day round voyage
}

# DOE destinations; other countries are left out
ASIA = ["Japan", "South Korea", "China", "Taiwan", "India", "Thailand", "Singapore",
        "Bangladesh", "Pakistan", "Philippines", "Indonesia", "Malaysia"]
EUROPE = ["Netherlands", "France", "United Kingdom", "Spain", "Italy", "Germany", "Belgium",
          "Poland", "Portugal", "Lithuania", "Greece", "Croatia", "Turkiye", "Finland", "Malta"]
