#!/usr/bin/env python3
"""Hourly outdoor temperature bins per city, from the Open-Meteo historical archive (ERA5 reanalysis, 2020-2024), for the heat pump vs gas tool.
Writes data/hp-vs-gas/climate-bins.json: for each city (path key from data/city-centres.json) the average hours per year in 5 F bins
(bin key = lower edge in F, -40 to 100) plus the 99% design temperature (F). Resumes: cities already in the file are skipped.
Usage: python3 scripts/pull_climate_bins.py"""
import json, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/hp-vs-gas/climate-bins.json"
START, END = "2020-01-01", "2024-12-31"
YEARS = 5


# one representative city per state for the 50-state table (largest metro, or a mid-state city where the largest is an outlier)
STATE_REP = {"Alabama": ("Birmingham", 33.52, -86.80), "Alaska": ("Anchorage", 61.22, -149.90), "Arizona": ("Phoenix", 33.45, -112.07), "Arkansas": ("Little Rock", 34.75, -92.29),
 "California": ("Sacramento", 38.58, -121.49), "Colorado": ("Denver", 39.74, -104.99), "Connecticut": ("Hartford", 41.76, -72.67), "Delaware": ("Wilmington", 39.74, -75.55),
 "District of Columbia": ("Washington", 38.91, -77.04), "Florida": ("Orlando", 28.54, -81.38), "Georgia": ("Atlanta", 33.75, -84.39), "Hawaii": ("Honolulu", 21.31, -157.86),
 "Idaho": ("Boise", 43.62, -116.20), "Illinois": ("Chicago", 41.88, -87.63), "Indiana": ("Indianapolis", 39.77, -86.16), "Iowa": ("Des Moines", 41.59, -93.62),
 "Kansas": ("Wichita", 37.69, -97.34), "Kentucky": ("Louisville", 38.25, -85.76), "Louisiana": ("New Orleans", 29.95, -90.07), "Maine": ("Portland", 43.66, -70.26),
 "Maryland": ("Baltimore", 39.29, -76.61), "Massachusetts": ("Boston", 42.36, -71.06), "Michigan": ("Detroit", 42.33, -83.05), "Minnesota": ("Minneapolis", 44.98, -93.27),
 "Mississippi": ("Jackson", 32.30, -90.18), "Missouri": ("St. Louis", 38.63, -90.20), "Montana": ("Billings", 45.78, -108.50), "Nebraska": ("Omaha", 41.26, -95.93),
 "Nevada": ("Las Vegas", 36.17, -115.14), "New Hampshire": ("Manchester", 42.99, -71.46), "New Jersey": ("Newark", 40.74, -74.17), "New Mexico": ("Albuquerque", 35.08, -106.65),
 "New York": ("Albany", 42.65, -73.76), "North Carolina": ("Charlotte", 35.23, -80.84), "North Dakota": ("Fargo", 46.88, -96.79), "Ohio": ("Columbus", 39.96, -83.00),
 "Oklahoma": ("Oklahoma City", 35.47, -97.52), "Oregon": ("Portland", 45.52, -122.68), "Pennsylvania": ("Harrisburg", 40.27, -76.88), "Rhode Island": ("Providence", 41.82, -71.41),
 "South Carolina": ("Columbia", 34.00, -81.03), "South Dakota": ("Sioux Falls", 43.55, -96.73), "Tennessee": ("Nashville", 36.16, -86.78), "Texas": ("Dallas", 32.78, -96.80),
 "Utah": ("Salt Lake City", 40.76, -111.89), "Vermont": ("Burlington", 44.48, -73.21), "Virginia": ("Richmond", 37.54, -77.44), "Washington": ("Seattle", 47.61, -122.33),
 "West Virginia": ("Charleston", 38.35, -81.63), "Wisconsin": ("Milwaukee", 43.04, -87.91), "Wyoming": ("Cheyenne", 41.14, -104.82)}


# Canadian cities that have no installer folder (so no entry in city-centres.json) but are in the Canada comparison (added 2026-12-07)
EXTRA_CITIES = {"sk/saskatoon": (52.13, -106.67), "sk/regina": (50.45, -104.61), "mb/winnipeg": (49.90, -97.14), "mb/brandon": (49.85, -99.95),
                "qc/montreal": (45.50, -73.57), "qc/quebec-city": (46.81, -71.21), "vt/montpelier": (44.26, -72.58)}


def fetch(lat, lon):
    url = (f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={START}&end_date={END}"
           "&hourly=temperature_2m&temperature_unit=fahrenheit&timezone=GMT")
    for wait in (5, 20, 60, 180):
        r = subprocess.run(["curl", "-s", "-m", "90", url], capture_output=True, text=True).stdout
        try:
            d = json.loads(r)
            if "hourly" in d:
                return [t for t in d["hourly"]["temperature_2m"] if t is not None]
        except ValueError:
            pass
        print("  retry in", wait, r[:120], flush=True)
        time.sleep(wait)
    return None


def main():
    cities = {p: v for p, v in json.loads((ROOT / "data/city-centres.json").read_text()).items()}
    for st, (nm, la, lo) in STATE_REP.items():
        cities[f"/state/{st}/x/"] = [la, lo]
    for k, (la, lo) in EXTRA_CITIES.items():
        cities[f"/extra/{k}/x/"] = [la, lo]
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    seen = set()
    for path, (lat, lon) in cities.items():
        key = path.strip("/").split("/", 1)[1].rsplit("/", 1)[0] if path.startswith("/extra/") else path.strip("/").split("/")[1] + "|state" if path.startswith("/state/") else "/".join(path.strip("/").split("/")[1:3])  # region/city
        if key in seen or key in done:
            continue
        seen.add(key)
        temps = fetch(lat, lon)
        if not temps:
            print("FAILED", key, flush=True)
            continue
        bins = {}
        for t in temps:
            b = max(-40, min(100, int(t // 5 * 5)))
            bins[b] = bins.get(b, 0) + 1
        s = sorted(temps)
        design = s[int(len(s) * 0.01)]
        done[key] = {"lat": lat, "lon": lon, "hours": {str(b): round(n / YEARS) for b, n in sorted(bins.items())}, "design_f": round(design, 1),
                     "avg_f": round(sum(temps) / len(temps), 1), "n": len(temps)}
        OUT.write_text(json.dumps(done, indent=0) + "\n")
        print(key, done[key]["design_f"], flush=True)
        time.sleep(1.5)


if __name__ == "__main__":
    main()
