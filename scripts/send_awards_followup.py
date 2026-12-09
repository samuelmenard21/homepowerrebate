#!/usr/bin/env python3
"""Follow-up to the award winners emailed on 2026-12-08 (they got the short email without the badge code).

  python3 scripts/build_awards_emails.py                   # rebuild the emails first
  python3 scripts/send_awards_followup.py --test you@x.com  # one sample, subject starts [TEST]
  python3 scripts/send_awards_followup.py --send            # sends to every 2026-12-08 recipient; not before 2026-12-14

Same body as the current award email (badge code, webmaster link, Facebook, profile link) with one line on top.
Skips anyone in outreach/suppress.txt, hold.txt or already in data/awards/followups.csv. Logged there (git add -f)."""
import argparse, csv, datetime, sys, time
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import send_awards as S

FOLLOW = S.ROOT / "data/awards/followups.csv"
SINCE, NOT_BEFORE = "2026-12-08", datetime.date(2026, 12, 14)
LEAD = ('<p style="margin:0 0 14px">Congratulations again. Ranking this high on Google takes real work on the product and the service, '
        'and your customers noticed. If you have not seen it yet, your page on HomePowerRebate is new to you, so it is linked below.</p>'
        '<p style="margin:0 0 14px">HomePowerRebate helps homeowners understand the rebates in their city, then points them to the best local installers. That is why we rank by Google reviews.</p>')
OLD_ASK = "<b>Please put your badge on your website.</b> Paste this code into your home page or footer. It links to your winner page on HomePowerRebate.com, so visitors see you were picked on Google reviews and nobody paid for it."
NEW_ASK = ("<b>One extra, if you want it:</b> a badge you can link from your own website to your page on HomePowerRebate. "
           "That page has more about your reviews and the rebates your customers can claim. Paste this code into your home page or footer if it suits you.")
OLD_TXT = "Please put your badge on your website. Paste this code into your home page or footer. It links to your winner page on HomePowerRebate.com, so visitors see you were picked on Google reviews and nobody paid for it:"
NEW_TXT = "One extra, if you want it: a badge you can link from your own website to your page on HomePowerRebate. That page has more about your reviews and the rebates your customers can claim. Paste this code into your home page or footer if it suits you:"


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--test")
    a.add_argument("--send", action="store_true")
    a.add_argument("--limit", type=int, default=120)
    o = a.parse_args()
    rows = {r["to"].lower(): r for r in csv.DictReader((S.EM / "index.tsv").open(encoding="utf-8"), delimiter="\t")}
    addr, k = S.address(), S.key()

    def build(r):
        htm, txt, att = S.message(r, addr)
        i = htm.index("<p ", htm.index("<td class=\"pg tx\""))
        htm = (htm[:i] + LEAD + htm[i:]).replace(OLD_ASK, NEW_ASK)
        txt = ("Congratulations again. Ranking this high on Google takes real work on the product and the service, and your customers noticed. "
               "If you have not seen it yet, your page on HomePowerRebate is new to you, so it is linked below.\n\nHomePowerRebate helps homeowners understand the rebates in their city, then points them to the best local installers. That is why we rank by Google reviews.\n\n" + txt).replace(OLD_TXT, NEW_TXT)
        assert NEW_ASK in htm and NEW_TXT in txt
        subj = r["subject"].split(" made our ")[0] + ": your 2026 award"
        return subj, htm, txt, att

    if o.test:
        r = next(iter(rows.values()))
        s, h, t, att = build(r)
        print("test id", S.send(o.test, "[TEST] " + s, h, t, att, k))
        return
    if not o.send:
        sys.exit("Use --test ADDRESS or --send.")
    if datetime.date.today() < NOT_BEFORE:
        sys.exit(f"Follow-ups wait until {NOT_BEFORE} (Sam: next week).")
    targets = [x["email"].lower() for x in csv.DictReader(S.LOG.open()) if x["sent_at"].startswith(SINCE) and x["channel"] == "resend"]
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
            w.writerow(["email", "subject", "resend_id", "sent_at"])
        for e in targets:
            if n >= o.limit:
                break
            if e in done or e in sup or e not in rows:
                continue
            s, h, t, att = build(rows[e])
            try:
                rid = S.send(rows[e]["to"], s, h, t, att, k)
            except Exception as ex:
                print("FAILED", e, ex)
                continue
            w.writerow([rows[e]["to"], s, rid, datetime.datetime.now().isoformat(timespec="seconds")])
            fh.flush()
            n += 1
            print(n, e, s[:70])
            time.sleep(0.7)
    print(f"Sent {n} follow-ups.")


if __name__ == "__main__":
    main()
