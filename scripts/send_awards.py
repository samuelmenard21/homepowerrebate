#!/usr/bin/env python3
"""Send the 2026 award winner emails through Resend, from hello@homepowerrebate.com (reply-to hello@).

  python3 scripts/build_awards_emails.py                      # builds data/awards/emails/ first
  python3 scripts/send_awards.py --test you@example.com        # one sample (first winner) to you, subject starts [TEST]
  python3 scripts/send_awards.py --send --limit 10             # next 10 winners with the most Google reviews
  python3 scripts/send_awards.py --send --limit 40 --skip-flag already-contacted   # only companies outreach has not emailed

The Gmail connector can only send from the personal account, so winner emails go through Resend like outreach/send.py.
Key: RESEND_API_KEY, else the Mac keychain item outreach/send.py saved (service hpr-outreach-resend). Mailing address from
outreach/config.json (CASL/CAN-SPAM footer). Logged to data/awards/sent.csv (git add -f); an email in that log, in
outreach/suppress.txt or in outreach/sent.csv with a 'remove' reply is never sent again. The shield is a hosted image
(homepowerrebate.com/assets/awards) and the square social image is attached. No price or 'free' wording."""
import argparse, base64, csv, datetime, json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EM = ROOT / "data/awards/emails"
LOG = ROOT / "data/awards/sent.csv"
FROM = "Sam Menard <hello@homepowerrebate.com>"
SITE = "https://homepowerrebate.com"
DAILY_CAP = 60


def key():
    k = os.environ.get("RESEND_API_KEY", "")
    if not k:
        o = subprocess.run(["security", "find-generic-password", "-s", "hpr-outreach-resend", "-w"], capture_output=True, text=True)
        k = o.stdout.strip() if o.returncode == 0 else ""
    if not k:
        sys.exit("No Resend key: set RESEND_API_KEY or run outreach/send.py once to save it in the keychain.")
    return k


def address():
    for p in (ROOT / "outreach/config.json", Path("/Users/sammenard/Downloads/Powerrebate/outreach/config.json")):
        if p.exists():
            return json.loads(p.read_text())["mailing_address"]
    sys.exit("No mailing address in outreach/config.json")


def reviews():
    d = json.loads((ROOT / "data/awards/2026.json").read_text(encoding="utf-8"))
    rv = {}
    for cs in d["winners"].values():
        for c in cs:
            for w in c["winners"]:
                e = (w.get("email") or "").lower()
                rv[e] = max(rv.get(e, 0), w["reviews"])
    return rv


def suppressed():
    s = set()
    for p in (ROOT / "outreach/suppress.txt", Path("/Users/sammenard/Downloads/Powerrebate/outreach/suppress.txt")):
        if p.exists():
            s |= {x.strip().lower() for x in p.read_text().splitlines() if x.strip() and not x.startswith("#")}
    return s


def message(r, addr):
    htm = (EM / r["html"]).read_text(encoding="utf-8")
    txt = (EM / r["txt"] if "txt" in r else EM / r["html"].replace(".htm", ".txt")).read_text(encoding="utf-8")
    shield = f"{SITE}/{r['shield_png']}".replace("/assets", "/assets", 1)
    htm = htm.replace("cid:att0", shield)
    foot = (f'<p style="margin:0 0 24px;font-size:12px;line-height:1.5;color:#6b7b7d;text-align:center">HomePowerRebate, {addr}<br>'
            f"You are receiving this because your business email is listed publicly. Reply \"remove\" and we won't email you again.</p>")
    htm = htm.replace("</td></tr></table></td></tr></table></body></html>", foot + "</td></tr></table></td></tr></table></body></html>")
    txt += f"\n--\nHomePowerRebate, {addr}\nYou are receiving this because your business email is listed publicly. Reply \"remove\" and we won't email you again.\n"
    share = ROOT / r["share_png"]
    att = [{"filename": share.name, "content": base64.b64encode(share.read_bytes()).decode()}] if share.exists() else []
    return htm, txt, att


def send(to, subject, htm, txt, att, k):
    data = {"from": FROM, "to": [to], "subject": subject, "html": htm, "text": txt, "reply_to": "hello@homepowerrebate.com"}
    if att:
        data["attachments"] = att
    req = urllib.request.Request("https://api.resend.com/emails", method="POST", data=json.dumps(data).encode(),
                                 headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json", "User-Agent": "hpr-awards"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.load(resp).get("id")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--test")
    a.add_argument("--send", action="store_true")
    a.add_argument("--limit", type=int, default=10)
    a.add_argument("--cap", type=int, default=DAILY_CAP, help="daily cap (default 60); raise only on purpose")
    a.add_argument("--skip-flag", default="", help="skip rows with this flag in index.tsv (e.g. already-contacted)")
    a.add_argument("--only", default="", help="comma list of emails to send to")
    o = a.parse_args()
    rows = list(csv.DictReader((EM / "index.tsv").open(encoding="utf-8"), delimiter="\t"))
    rv = reviews()
    rows.sort(key=lambda r: -rv.get(r["to"].lower(), 0))
    addr, k = address(), key()
    if o.test:
        r = rows[0]
        htm, txt, att = message(r, addr)
        print("test id", send(o.test, "[TEST] " + r["subject"], htm, txt, att, k), "to", o.test, "|", r["to"])
        return
    if not o.send:
        sys.exit("Use --test ADDRESS or --send.")
    done = {x["email"].lower() for x in csv.DictReader(LOG.open())} if LOG.exists() else set()
    sup = suppressed()
    hold = ROOT / "data/awards/hold.txt"  # addresses to check by hand before sending (one per line)
    if hold.exists():
        sup |= {x.split("#")[0].strip().lower() for x in hold.read_text().splitlines() if x.split("#")[0].strip()}
    only = {x.strip().lower() for x in o.only.split(",") if x.strip()}
    today = datetime.date.today().isoformat()
    sent_today = sum(1 for x in csv.DictReader(LOG.open()) if x["sent_at"].startswith(today)) if LOG.exists() else 0
    limit = min(o.limit, max(0, o.cap - sent_today))
    new = not LOG.exists()
    n = 0
    with LOG.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["email", "subject", "resend_id", "sent_at", "channel"])
        for r in rows:
            if n >= limit:
                break
            e = r["to"].lower()
            if re.match(r"(jobs|careers|hr|recruit|billing|accounting|leadsarchive|abuse|postmaster)@", e):
                continue  # not a customer-facing inbox
            if e in done or e in sup or (only and e not in only) or (o.skip_flag and r["flag"] == o.skip_flag):
                continue
            htm, txt, att = message(r, addr)
            try:
                rid = send(r["to"], r["subject"], htm, txt, att, k)
            except Exception as ex:
                print("FAILED", r["to"], ex)
                continue
            w.writerow([r["to"], r["subject"], rid, datetime.datetime.now().isoformat(timespec="seconds"), "resend"])
            fh.flush()
            done.add(e)  # a company with two wins in two cities has one address: email it once
            n += 1
            print(n, r["to"], r["subject"][:70])
            time.sleep(0.7)
    print(f"Sent {n} (daily cap {o.cap}, {sent_today} already sent today).")


if __name__ == "__main__":
    main()
