"""
station_data_quality.py : data-quality assessment of the Visakhapatnam charging-station listings.
Usage: python station_data_quality.py path/to/listings.csv   (olc.py must be in the same folder).
The raw listings are not included in this repository.
It does NOT build a station locator; it measures whether the listings are reliable enough to build one.
"""
import math, re
import pandas as pd
from olc import recover

import sys
FILE = sys.argv[1] if len(sys.argv) > 1 else "visakhapatnam_ev_charging_stations_planning_clean.csv"
REF = (17.7231, 83.3013)                      # approximate centre of Visakhapatnam, used to expand short Plus Codes
d = pd.read_csv(FILE)

def km(a, b, c, e):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((e - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

d["Pincode"] = d["Address"].str.extract(r"(\d{6})\s*$", expand=False)
d["Plus Code"] = d["Address"].str.extract(r"\b([23456789CFGHJMPQRVWX]{4,8}\+[23456789CFGHJMPQRVWX]{2,3})\b", expand=False)
dec = d["Plus Code"].dropna().apply(lambda c: pd.Series(recover(c, *REF), index=["PC_Lat", "PC_Lon"]))
d = d.join(dec)
d["Diff_km"] = d.apply(lambda r: km(r.PC_Lat, r.PC_Lon, r.Latitude, r.Longitude)
                       if pd.notna(r.PC_Lat) and pd.notna(r.Latitude) else None, axis=1)

n = len(d)
print(f"Listings: {n} from {d['Source URL'].nunique()} source(s)")
print(f"Operational status verified: {(~d['Operational Status'].str.startswith('Unverified')).sum()} of {n}")
print(f"With coordinates in file: {d['Latitude'].notna().sum()} ({d['Latitude'].notna().mean():.1%})")
print(f"Address contains a Plus Code: {d['Plus Code'].notna().sum()} ({d['Plus Code'].notna().mean():.1%})")
print(f"Pricing text with stray trailing digits: {d['Pricing'].str.contains(r'kWh\d').sum()} of {n}")
print(f"Repeated station names (different addresses): {d['Station Name'].duplicated().sum()}")
print(f"Listings in city pincodes 5300xx: {d['Pincode'].str.startswith('5300').sum()}; distinct pincodes: {d['Pincode'].nunique()}")
print(f"Slow AC (3.3/7.4 kW): {d['Power (kW)'].isin(['3.3 kW','7.4 kW']).sum()}; DC fast (30/60 kW): {d['Power (kW)'].isin(['30 kW','60 kW']).sum()}")
both = d.dropna(subset=["Diff_km"])
print(f"\nCoordinate vs Plus Code location, {len(both)} listings with both:")
print(both[["Station Name", "Diff_km"]].round(2).to_string(index=False))
print(f"Disagreement range: {both['Diff_km'].min():.1f} to {both['Diff_km'].max():.1f} km")
d.to_csv("visakhapatnam_listings_assessed.csv", index=False)
