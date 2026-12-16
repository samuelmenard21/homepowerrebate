#!/usr/bin/env python3
"""Follow-up to the award winners emailed on 2026-12-08 (they got the short email without the badge code).

  python3 scripts/build_awards_emails.py                   # rebuild the emails first
  python3 scripts/send_awards_followup.py --test you@x.com  # one sample, subject starts [TEST]
  python3 scripts/send_awards_followup.py --send            # sends to every 2026-12-08 recipient; not before 2026-12-14

Same body as the current award email (badge code, webmaster link, Facebook, profile link) with one line on top.
Skips anyone in outreach/suppress.txt, hold.txt or already in data/awards/followups.csv. Logged there (git add -f)."""
import argparse, csv, datetime, json, sys, time, urllib.request
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import send_awards as S

FOLLOW = S.ROOT / "data/awards/followups.csv"
SINCE, UNTIL, NOT_BEFORE = "2026-12-06", "2026-12-09", datetime.date(2026, 12, 14)  # first emails sent Dec 6 to 8 (later ones got the full email)


def send_plain(to, subject, text, k):
    data = {"from": S.FROM, "to": [to], "subject": subject, "text": text, "reply_to": "hello@homepowerrebate.com"}
    req = urllib.request.Request("https://api.resend.com/emails", method="POST", data=json.dumps(data).encode(),
                                 headers={"Authorization": f"Bearer {k}", "Content-Type": "application/json", "User-Agent": "hpr-awards"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        return json.load(resp).get("id")


def plain_text(r, addr):
    t = (S.EM / r["html"].replace(".htm", ".pl.txt")).read_text(encoding="utf-8")
    return t + f"\n--\nHomePowerRebate, {addr}\nYou are receiving this because your business email is listed publicly. Reply \"remove\" and we won't email you again.\n"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--test")
    a.add_argument("--send", action="store_true")
    a.add_argument("--test-plain")
    a.add_argument("--limit", type=int, default=300)
    o = a.parse_args()
    rows = {r["to"].lower(): r for r in csv.DictReader((S.EM / "index.tsv").open(encoding="utf-8"), delimiter="\t")}
    addr, k = S.address(), S.key()

    def build(r):
        r2 = dict(r, html=r["html"].replace(".htm", ".fu.htm"), txt=r["html"].replace(".htm", ".fu.txt"))
        htm, txt, att = S.message(r2, addr)
        return (S.EM / r["html"].replace(".htm", ".fu.subject")).read_text(encoding="utf-8"), htm, txt, att

    if o.test:
        r = next(iter(rows.values()))
        s, h, t, att = build(r)
        print("test id", S.send(o.test, "[TEST] " + s, h, t, att, k))
        return
    if o.test_plain:
        r = next(iter(rows.values()))
        print("test id", send_plain(o.test_plain, "[TEST] " + (S.EM / r["html"].replace(".htm", ".fu.subject")).read_text(encoding="utf-8"), plain_text(r, addr), k))
        return
    if not o.send:
        sys.exit("Use --test ADDRESS or --send.")
    if datetime.date.today() < NOT_BEFORE:
        sys.exit(f"Follow-ups wait until {NOT_BEFORE} (Sam: next week).")
    targets = [x["email"].lower() for x in csv.DictReader(S.LOG.open()) if SINCE <= x["sent_at"][:10] < UNTIL and x["channel"] == "resend"]
    done = {x["email"].lower() for x in csv.DictReader(FOLLOW.open())} if FOLLOW.exists() else set()
    sup = S.suppressed()
    hold = S.ROOT / "data/awards/hold.txt"
    if hold.exists():
        sup |= {x.split("#")[0].strip().lower() for x in hold.read_text().splitlines() if x.split("#")[0].strip()}
    new = not FOLLOW.exists()
    n = 0
    with FOLLOW.open("a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["email", "subject", "resend_id", "sent_at", "variant"])
        for i, e in enumerate(targets):
            if n >= o.limit:
                break
            if e in done or e in sup or e not in rows:
                continue
            plain = True  # 2026-12-14 (Sam): everyone gets the plain-text note; the designed email is no longer sent
            s, h, t, att = build(rows[e])
            try:
                rid = send_plain(rows[e]["to"], s, plain_text(rows[e], addr), k) if plain else S.send(rows[e]["to"], s, h, t, att, k)
            except Exception as ex:
                print("FAILED", e, ex)
                continue
            w.writerow([rows[e]["to"], s, rid, datetime.datetime.now().isoformat(timespec="seconds"), "plain" if plain else "designed"])
            fh.flush()
            n += 1
            print(n, e, "plain" if plain else "designed", s[:60])
            time.sleep(0.7)
    print(f"Sent {n} follow-ups.")


if __name__ == "__main__":
    main()
