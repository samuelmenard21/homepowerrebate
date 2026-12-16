#!/usr/bin/env python3
"""Fail when an installer profile's rank, total, rating or review count differs from its ranking page.

Profiles must show the same numbers as /installers/<region>/<city>/<service>/ (built from the ranking CSVs). Fix with
`python3 scripts/sync_profile_rankings.py`. Profiles of companies with no ranking page left (152 on 2026-12-16) and
the few with a trade the ranking data cannot place are listed by the sync tool but do not fail this check.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_profile_rankings as s  # noqa: E402

sys.exit(s.main(["--report"]))
