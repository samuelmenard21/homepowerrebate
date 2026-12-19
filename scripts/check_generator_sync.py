#!/usr/bin/env python3
"""Do the shared-shell generators still reproduce the live pages?

Every generator that builds pages with build_furnace_pages.shell() or the build_ca_pages city shell (in each mode) is re-run in a scratch git worktree (HEAD plus
this checkout's uncommitted and git-ignored data files), followed by the nav/footer restamp. Any page that would
change is listed, and a page whose CSS no longer matches its registered template variant is flagged STYLE (its
design would change). Exit status 1 if anything would change. Nothing in this checkout is touched.

Usage: python3 scripts/check_generator_sync.py [generator ...]   (default: every shell generator)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import apply_canonical_nav_footer as nf  # noqa: E402
# needs arguments or is not a page builder
SKIP = {"build_monthly_rebate_report", "page_kit", "city_pages", "capture_build"}
from post_steps import run as run_post_steps  # noqa: E402  (one list, shared with scripts/post_steps.py)
from build_hubs import HUB as HUB_STEPS  # noqa: E402
# (the restamp converts a fresh generator <style> block to its template file on its second pass, after adding font fallbacks)
TPL_RE = re.compile(r'/assets/tpl/([\w-]+)\.css')
EXTRA = ["build_ca_sacramento", "build_ca_sf", "build_ca_sj", "build_ca_la", "build_installer_rankings", "build_rebate_sheets",
         "build_advisor_directory", "build_installer_profiles", "build_learn_articles", "build_learn_hubs"]


_DATE = re.compile(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}\b|\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b")


def _words(html):
    """Visible words of a page, every date folded to one token."""
    return nf.visible_words(_DATE.sub("DATE", html))


def git(*a, cwd=ROOT, check=True):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=check).stdout


def generators():
    """Every page generator to re-run, as command strings: the furnace-shell generators, plus every builder on the
    shared city-page shell (build_ca_pages) once per mode it supports (cities, --hubs, --state/--state-hub)."""
    gens = {"build_furnace_pages"}
    for p in (ROOT / "scripts").glob("build_*.py"):
        if re.search(r"^from build_furnace_pages import .*\bshell\b", p.read_text(encoding="utf-8"), re.M):
            gens.add(p.stem)
    runs = sorted((gens | set(EXTRA)) - SKIP)
    for p in sorted((ROOT / "scripts").glob("*.py")):
        t = p.read_text(encoding="utf-8")
        wrapper = bool(re.search(r"^\s*city_pages\.main\(", t, re.M))  # a region wrapper on the shared engine (always has --hubs)
        if p.stem in SKIP or p.stem in gens or not (wrapper or ((p.stem == "build_ca_pages" or re.search(r"^import build_ca_pages\b", t, re.M)) and "<!DOCTYPE" in t)):
            continue
        runs.append(p.stem)
        runs += [f"{p.stem} {flag}" for flag in ("--hubs", "--state", "--state-hub") if f'"{flag}"' in t or (wrapper and flag == "--hubs")]
    return runs


def main():
    gens = sys.argv[1:] or generators()
    tmp = Path(tempfile.mkdtemp(prefix="hpr-gensync-"))
    wt = tmp / "wt"
    git("worktree", "add", "-q", "--detach", str(wt), "HEAD")
    try:
        # overlay this checkout: uncommitted tracked changes, untracked files, and ignored generator inputs
        changed = [l[3:] for l in git("status", "--porcelain", "--untracked-files=all").splitlines()]
        ignored = [f for f in git("ls-files", "-o", "-i", "--exclude-standard").splitlines()
                   if f.startswith(("data/", "installers/")) and ".wrangler" not in f and "credentials" not in f]
        for f in changed + ignored:
            f = f.split(" -> ")[-1].strip('"')
            src, dst = ROOT / f, wt / f
            if src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            elif not src.exists() and dst.exists():
                dst.unlink()
        git("add", "-A", cwd=wt)
        git("-c", "user.name=sync", "-c", "user.email=sync@localhost", "commit", "-q", "--no-verify", "--allow-empty",
            "-m", "baseline", cwd=wt)
        owners = owner = {}
        for g in gens:
            name, *args = g.split()
            r = subprocess.run([sys.executable, f"scripts/{name}.py", *args], cwd=wt, capture_output=True, text=True)
            if r.returncode:
                print(f"{g}: FAILED\n{r.stderr.strip()[-400:]}")
            for line in git("status", "--porcelain", cwd=wt).splitlines():
                owner.setdefault(line[3:], g)
        # the same post-steps the pipeline runs after any generator (scripts/post_steps.py)
        if True:  # hub base pages (--state, and Illinois's --hubs pseudo-city) need the hub blocks; the hub steps are idempotent
            for step in HUB_STEPS:
                subprocess.run([sys.executable, f"scripts/{step}"], cwd=wt, capture_output=True, text=True)
        run_post_steps(cwd=wt)
        diffs = [l[3:] for l in git("status", "--porcelain", cwd=wt).splitlines()]
        counts, by_owner = {}, {}
        for f in sorted(diffs):
            if not f.endswith(".html"):
                continue
            s = (wt / f).read_text(encoding="utf-8", errors="replace")
            was = git("show", f"HEAD:{f}", cwd=wt, check=False)
            # STYLE: the page would lose its live template variant (inline CSS left, or linked to another variant)
            # the inline critical-CSS block also starts with :root{--ink, so it is cut out first; a page only counts as losing its design when
            # a stray inline stylesheet appears that the live page does not have, or its template stylesheet changes
            strip = lambda h: re.sub(r"<!-- CRITICAL-CSS-START -->[\s\S]*?<!-- CRITICAL-CSS-END -->", "", h)
            inline = lambda h: bool(re.search(r"<style[^>]*>\s*:root\{--ink", strip(h)))
            style = (inline(s) and not inline(was)) or TPL_RE.findall(s) != TPL_RE.findall(was)
            d = git("diff", "-U0", "--", f, cwd=wt)
            n = sum(1 for l in d.splitlines() if l[:1] in "+-" and l[:3] not in ("+++", "---"))
            # visible words with dates folded to one token, so a "checked"/"Page updated" date that moves is not a change in what the page says
            was_w, now_w = _words(was), _words(s)
            lost, gained = sorted(was_w - now_w), sorted(now_w - was_w)
            # STYLE = design would change; LOST = words would disappear; ADDED = only new words (a link, a section); MARKUP = no visible
            # change at all (attribute order, meta tag order, whitespace, a date); only the first three fail the check
            tag = "STYLE" if style else "LOST " if lost else "ADDED" if gained else "MARKUP"
            owner = owners.get(f, "restamp")
            counts[tag.strip()] = counts.get(tag.strip(), 0) + 1
            by_owner.setdefault(owner, {}).setdefault(tag.strip(), 0)
            by_owner[owner][tag.strip()] += 1
            extra = f"  lost: {' '.join(lost[:12])}" if lost else (f"  added: {' '.join(gained[:12])}" if gained and tag == "ADDED" else "")
            print(f"{tag} {n:5d} lines  {f}  ({owner}){extra}")
        bad = sum(v for k, v in counts.items() if k != "MARKUP")
        print("\nBy generator (STYLE / LOST / ADDED / MARKUP):")
        for o, c in sorted(by_owner.items(), key=lambda kv: -sum(kv[1].values())):
            print(f"  {o:34s} " + " / ".join(str(c.get(k, 0)) for k in ("STYLE", "LOST", "ADDED", "MARKUP")))
        if os.environ.get("DIFF"):
            Path(os.environ["DIFF"]).write_text(git("diff", "-U0", cwd=wt), encoding="utf-8")
        print(f"\n{len(gens)} generators re-run; {bad} pages would change in what they show or how they look; "
              f"{counts.get('MARKUP', 0)} differ only in markup or dates (not counted).")
        return 1 if bad else 0
    finally:
        if os.environ.get("KEEP"):
            print(f"kept {wt}")
        else:
            git("worktree", "remove", "--force", str(wt), check=False)
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
