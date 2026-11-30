#!/usr/bin/env python3
"""Write data/federal-income-lines.json: the after-tax household income line for the $10,000 federal heat pump tier, per province.

The lead router's confirmation email (sendFederalAlertConfirmation in lead-router.js) imports this file so it names the same
numbers as the alert box on the site (scripts/add_federal_alert.py, income_line). Both read fact federal-6 through
build_federal_qualify.thresholds(), which asserts the table's shape, so a change in Ottawa's wording fails here instead of
shipping a wrong number. Run after federal-6 changes, then `git add -f data/federal-income-lines.json` and `npx wrangler deploy`.
Usage: python3 scripts/build_federal_income_lines.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import add_federal_alert as alert  # noqa: E402


def main():
    out = {}
    for code, name in alert.PROVINCES:
        ln = alert.income_line(code)
        if ln:
            out[code] = {"name": name, "one": ln[0], "four": ln[1]}
    path = ROOT / "data" / "federal-income-lines.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}: {len(out)} provinces")


if __name__ == "__main__":
    main()
