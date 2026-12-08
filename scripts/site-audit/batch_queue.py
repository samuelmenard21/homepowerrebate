#!/usr/bin/env python3
"""
Pulls the next batch of BC installers (with email + website), audits them,
generates reports, and tracks who's already been queued so re-runs don't repeat.

Usage:
    .venv/bin/python batch_queue.py --batch-size 10
    .venv/bin/python batch_queue.py --batch-size 10 --min-help 30   # only installers who look like they need help

--min-help filters AFTER auditing (the score needs the live site). Installers below the
threshold are remembered in queue_state.json ("skipped") so they aren't re-audited unless
you lower --min-help later. Sites that block the audit bot are listed under "blocked"
and need a manual look.

Outputs:
    - reports/bc-batches/batch_NNN.json  (name, email, website, score, grade, report path)
    - reports/bc-batches/html/*.html     (the actual reports to attach/link)
    - queue_state.json                   (tracks who's been queued, so reruns give fresh names)
"""
import argparse
import json
from pathlib import Path

from audit import audit_installer
from generate_report import render_report, slugify

BC_CITIES = [
    "abbotsford", "burnaby", "chilliwack", "coquitlam", "fort-st-john",
    "kamloops", "kelowna", "langley", "maple-ridge", "nanaimo",
    "penticton", "prince-george", "richmond", "squamish", "surrey",
]

INSTALLERS_DIR = Path(__file__).resolve().parents[2] / "installers" / "json"
STATE_FILE = Path(__file__).resolve().parent / "queue_state.json"
BATCH_DIR = Path(__file__).resolve().parent / "reports" / "bc-batches"


def load_state():
    if STATE_FILE.exists():
        state = json.loads(STATE_FILE.read_text())
        state.setdefault("skipped", {})
        state.setdefault("blocked", [])
        return state
    return {"queued": [], "skipped": {}, "blocked": []}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))


def load_bc_installers():
    installers = []
    for city in BC_CITIES:
        fp = INSTALLERS_DIR / f"{city}.json"
        if not fp.exists():
            continue
        data = json.loads(fp.read_text())
        for installer in data:
            installer["_city"] = city
            installers.append(installer)
    return installers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-size", type=int, default=10)
    ap.add_argument("--min-help", type=int, default=0, help="Only keep installers whose help-needed score is at least this (0-100)")
    ap.add_argument("--max-audits", type=int, default=40, help="Safety cap on sites audited in one run")
    args = ap.parse_args()

    state = load_state()
    already_queued = set(state["queued"])

    all_installers = load_bc_installers()
    eligible = [
        i for i in all_installers
        if i.get("email") and i.get("website")
        and i.get("name") not in already_queued
        and i.get("name") not in state["blocked"]
        and state["skipped"].get(i.get("name"), {}).get("help", 100) >= args.min_help
    ]
    eligible.sort(key=lambda i: i.get("name") in state["skipped"])

    if not eligible:
        print("No more eligible BC installers (email + website) that haven't already been queued.")
        return

    html_dir = BATCH_DIR / "html"
    html_dir.mkdir(parents=True, exist_ok=True)

    batch_num = len(list(BATCH_DIR.glob("batch_*_full.json"))) + 1
    summary = []
    full_results = []

    batch = []
    audited = 0
    for installer in eligible:
        if len(batch) >= args.batch_size or audited >= args.max_audits:
            break
        print(f"Auditing: {installer['name']} ({installer['website']}) — {installer['_city']}")
        result = audit_installer(installer)
        audited += 1
        if result.get("blocked"):
            state["blocked"].append(installer["name"])
            print("  -> BLOCKED by site firewall, needs manual check; skipping")
            continue
        help_score = result.get("help_needed_score")
        if help_score is not None and help_score < args.min_help:
            state["skipped"][installer["name"]] = {"help": help_score, "grade": result.get("grade")}
            print(f"  -> help-needed {help_score} < {args.min_help}; skipped")
            continue
        batch.append(installer)
        result["email"] = installer["email"]
        result["city"] = installer["_city"]
        full_results.append(result)

        html = render_report(result)
        fname = slugify(result.get("name", "installer")) + ".html"
        (html_dir / fname).write_text(html)

        summary.append({
            "name": installer["name"],
            "email": installer["email"],
            "website": installer["website"],
            "city": installer["_city"],
            "score": result.get("score"),
            "grade": result.get("grade"),
            "help_needed_score": result.get("help_needed_score"),
            "report_path": str(html_dir / fname),
        })
        print(f"  -> score={result.get('score')} grade={result.get('grade')} help={result.get('help_needed_score')} report={html_dir / fname}")

    # Full audit data (breakdown, recommendations, growth ideas) — use THIS file to
    # regenerate reports later (e.g. after a template change). The plain batch_NNN.json
    # is a slim summary for quick reference only and is NOT enough to re-render a report.
    full_file = BATCH_DIR / f"batch_{batch_num:03d}_full.json"
    full_file.write_text(json.dumps(full_results, indent=2, default=str))

    batch_file = BATCH_DIR / f"batch_{batch_num:03d}.json"
    batch_file.write_text(json.dumps(summary, indent=2))

    state["queued"].extend(i["name"] for i in batch)
    for i in batch:
        state["skipped"].pop(i["name"], None)
    save_state(state)

    if not batch:
        print(f"\nNo installers met --min-help {args.min_help} in {audited} audits. Try a lower threshold.")
        return

    print(f"\nSaved batch of {len(summary)} to {batch_file}")
    print(f"Reports in {html_dir}")
    print(f"Audited {audited}, kept {len(batch)}, skipped {len(state['skipped'])} total below threshold, {len(state['blocked'])} blocked (manual check).")


if __name__ == "__main__":
    main()
