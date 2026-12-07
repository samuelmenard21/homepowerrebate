#!/usr/bin/env python3
"""Pull U.S. residential electricity (EIA Electric Power Monthly table 5.6.B) and natural gas (EIA Natural Gas Annual residential price)
by state into data/hp-vs-gas/eia-rates.json. Reads the public EIA pages; run when EIA publishes new data (electricity monthly, gas monthly/annual).
Usage: python3 scripts/pull_eia_rates.py"""
import html, json, re, subprocess, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ELEC = "https://www.eia.gov/electricity/monthly/epm_table_grapher.php?t=epmt_5_6_b"
GAS = "https://www.eia.gov/dnav/ng/ng_pri_sum_a_EPG0_PRS_DMcf_a.htm"
STATES = ["Alabama","Alaska","Arizona","Arkansas","California","Colorado","Connecticut","Delaware","District of Columbia","Florida","Georgia","Hawaii","Idaho","Illinois","Indiana","Iowa","Kansas","Kentucky","Louisiana","Maine","Maryland","Massachusetts","Michigan","Minnesota","Mississippi","Missouri","Montana","Nebraska","Nevada","New Hampshire","New Jersey","New Mexico","New York","North Carolina","North Dakota","Ohio","Oklahoma","Oregon","Pennsylvania","Rhode Island","South Carolina","South Dakota","Tennessee","Texas","Utah","Vermont","Virginia","Washington","West Virginia","Wisconsin","Wyoming"]


def get(url):
    return subprocess.run(["curl", "-sL", "-m", "60", "-A", "Mozilla/5.0", url], capture_output=True, text=True, check=True).stdout


def cells(row):
    return [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]


def main():
    et = get(ELEC)
    title = " ".join(cells(re.findall(r"<tr[^>]*>(.*?)</tr>", et, re.S)[1]))
    period = re.search(r"Year-to-Date through (\w+ \d{4})", title).group(1)
    elec = {}
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", et, re.S):
        c = cells(r)
        if c and c[0] in STATES + ["U.S. Total"] and len(c) > 2:
            elec[c[0]] = float(c[1])
    gt = get(GAS)
    gas = {}
    for r in gt.split('<tr class="DataRow">')[1:]:
        name = re.search(r'class="DataStub1">([^<]+)<', r)
        vals = re.findall(r'class="(?:DataB|Current2)">\s*([^<\s]*)\s*<', r)
        if name and vals:
            n = name.group(1).strip()
            n = "U.S. Total" if n == "U.S." else n
            try:
                gas[n] = float(vals[-1])
            except ValueError:
                gas[n] = None
    head = gt.split('DataStub1">Alabama')[0]
    gas["U.S. Total"] = float(re.findall(r'class="Current2">\s*([\d.]+)', head)[-1])
    rel = re.search(r"Release Date: ([\d/]+)", gt)
    miss = [s for s in STATES if s not in elec or not gas.get(s)]
    out = {"read_on": date.today().isoformat(), "electricity": {"source": ELEC, "unit": "cents per kWh", "period": period + " year to date, residential", "values": elec},
           "gas": {"source": GAS, "unit": "dollars per thousand cubic feet", "period": "2025 annual, residential", "release": rel.group(1) if rel else None, "values": gas},
           "mcf_to_therm": 10.37, "missing": miss}
    (ROOT / "data/hp-vs-gas/eia-rates.json").write_text(json.dumps(out, indent=1) + "\n")
    print(period, len(elec), len(gas), "missing:", miss, "US", elec.get("U.S. Total"), gas.get("U.S. Total"))


if __name__ == "__main__":
    main()
