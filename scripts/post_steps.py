#!/usr/bin/env python3
"""The post-steps to run after any page generator, in one place (2026-10-16).

check_generator_sync.py runs this same list, so what you run by hand and what the sync check expects cannot drift apart.
Order matters:
- the restamp first, so a freshly generated page has its footer markers before anything is placed relative to them
  (build_internal_boosts used to run first and skipped fresh pages, so its boxes vanished after every rebuild);
- marker-based injectors next (internal link boxes, deadline notes, the federal callout then its email alert box, breadcrumb JSON-LD: the visible-trail version
  before the URL-path version, because each skips pages that already have a BreadcrumbList);
- SEO and link fixes, then the restamp twice (the second pass matches a fresh <style> block to its template file).
Every step is idempotent: running the whole list twice changes nothing the second time.

  python3 scripts/post_steps.py            # run all steps
  python3 scripts/post_steps.py --list     # print the order
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = ["adopt_template_variants --family ranking", "apply_canonical_nav_footer", "restore_preserved_blocks", "build_internal_boosts", "build_installer_rankings --links-only", "fix_profile_quote_form", "sync_profile_rankings", "build_calculator --links-only", "build_hpwh_ns --links-only", "add_deadline_notes", "add_core_page_boxes", "add_reviewed_by", "add_federal_links", "add_federal_alert", "add_program_alerts", "add_youtube_embeds", "add_hub_search", "add_blog_photos", "add_learn_blocks", "add_on_housing_section", "add_national_quiz", "build_installers_front", "add_heat_pump_links", "add_installer_hub_links", "add_breadcrumb_jsonld", "add_breadcrumb_ld",
         "fix_seo_meta", "noindex_installers", "add_hreflang", "add_aeo_markup", "link_orphans", "link_discovered", "add_hp_gas_highlight", "add_city_cost_box", "add_city_cold_box", "add_cost_seo", "add_cost_blog_links", "add_calculator_links", "add_award_badges", "add_award_links", "fix_redirected_links", "follow_official_sources", "tag_official_links", "fix_heading_order", "build_about_coverage", "link_author_byline",
         "apply_canonical_nav_footer", "apply_canonical_nav_footer"]


def run(cwd: Path = ROOT, quiet: bool = True) -> list:
    """Run every step in cwd; returns the names of steps that failed."""
    failed = []
    for step in STEPS:
        name, *args = step.split()
        r = subprocess.run([sys.executable, f"scripts/{name}.py", *args], cwd=cwd, capture_output=quiet, text=True)
        if r.returncode:
            failed.append(step)
            if quiet:
                print(f"{step} FAILED:", (r.stderr or "").strip()[-600:])
    return failed


if __name__ == "__main__":
    if "--list" in sys.argv:
        print("\n".join(STEPS))
        sys.exit(0)
    bad = run(quiet="--verbose" not in sys.argv)
    print("post-steps done" + (f"; failed: {', '.join(bad)}" if bad else ""))
    sys.exit(1 if bad else 0)
