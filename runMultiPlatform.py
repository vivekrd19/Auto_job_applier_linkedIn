# Author: Vivek V
# Copyright (C) 2026 Vivek V
# License: MIT License
# https://opensource.org/licenses/MIT

'''
Multi-Platform Job Application Bot
===================================
Entry point for running job automation across Indeed, Glassdoor, and Naukri.

Usage:
    python runMultiPlatform.py                  # uses config/ directly
    python runMultiPlatform.py --profile vivek  # uses profiles/vivek/config/

Profile setup:
    1. Create folder:  profiles/<name>/config/
    2. Copy into it:   personals.py, questions.py, platforms.py, search.py
    3. Edit each file with that user's details
    4. Run:            python runMultiPlatform.py --profile <name>

Configuration:
    config/platforms.py  — credentials, platform list, scheduling
    config/search.py     — search terms and location (shared with LinkedIn bot)
    config/personals.py  — your personal info
    config/questions.py  — answers to common application questions

Output CSVs:
    all excels/multi_platform_applied.csv
    all excels/multi_platform_failed.csv
'''

import os
import sys
import time
import argparse
import traceback
from datetime import datetime

# ── Profile selection — must be FIRST, before any config imports ───────────────
_parser = argparse.ArgumentParser(add_help=False)
_parser.add_argument("--profile", default=None, metavar="NAME",
                     help="Load config from profiles/<NAME>/config/ instead of config/")
_args, _ = _parser.parse_known_args()

if _args.profile:
    _profile_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "profiles", _args.profile
    )
    if not os.path.isdir(_profile_dir):
        print(f"\n[Runner] ERROR: Profile '{_args.profile}' not found.")
        print(f"         Expected folder: {_profile_dir}")
        print(f"         Create it with:  profiles/{_args.profile}/config/")
        print(f"         Then copy personals.py, questions.py, platforms.py, search.py into it.\n")
        sys.exit(1)
    sys.path.insert(0, _profile_dir)
    print(f"[Runner] Using profile: {_args.profile}  ({_profile_dir})")

# ── Headless patch — must happen BEFORE open_chrome starts Chrome ─────────────
from config.platforms import indeed_run_headless
if indeed_run_headless:
    import config.settings as _settings
    _settings.run_in_background = True

# ── Existing project utilities ────────────────────────────────────────────────
from modules.helpers    import print_lg, critical_error_log
from modules.open_chrome import driver, actions, wait   # starts Chrome on import
from modules.validator  import validate_config

# ── Platform bots ─────────────────────────────────────────────────────────────
from modules.indeed_bot    import IndeedBot
from modules.glassdoor_bot import GlassdoorBot
from modules.naukri_bot    import NaukriBot

# ── Shared search config (reused from LinkedIn bot) ───────────────────────────
from config.search    import search_terms, search_location

# ── Multi-platform config ──────────────────────────────────────────────────────
from config.platforms import (
    indeed_username,    indeed_password,
    glassdoor_username, glassdoor_password,
    naukri_username,    naukri_password,
    platforms_to_run,
    schedule_interval_hours,
    max_applications_per_run,
)


# ─────────────────────────────────────────────────────────────────────────────
# Platform registry
# Maps platform name → (BotClass, username, password)
# Add new platforms here without touching anything else.
# ─────────────────────────────────────────────────────────────────────────────
PLATFORM_REGISTRY = {
    "indeed":    (IndeedBot,    indeed_username,    indeed_password),
    "glassdoor": (GlassdoorBot, glassdoor_username, glassdoor_password),
    "naukri":    (NaukriBot,    naukri_username,    naukri_password),
}


# ─────────────────────────────────────────────────────────────────────────────
def run_one_cycle() -> None:
    """Run all configured platforms once."""
    print_lg(
        f"\n{'='*62}\n"
        f"  Multi-Platform Bot  |  {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"  Platforms : {platforms_to_run}\n"
        f"  Search    : {len(search_terms)} terms  |  Location: {search_location}\n"
        f"  Max jobs  : {max_applications_per_run} per platform\n"
        f"{'='*62}\n"
    )

    for name in platforms_to_run:
        entry = PLATFORM_REGISTRY.get(name.lower())
        if not entry:
            print_lg(f"[Runner] Unknown platform '{name}' — skipping.")
            continue

        BotClass, username, password = entry

        if not username or not password:
            print_lg(
                f"[Runner] '{name}' skipped — "
                f"no credentials set in config/platforms.py."
            )
            continue

        print_lg(f"\n[Runner] ── Starting {name.capitalize()} ──────────────────")
        try:
            bot = BotClass(driver, actions, wait, username, password)

            logged_in = bot.login()
            if not logged_in:
                print_lg(f"[Runner] {name.capitalize()} login failed — skipping.")
                continue

            bot.search_and_apply(
                search_terms=search_terms,
                location=search_location,
                max_jobs=max_applications_per_run,
            )
            bot.print_summary()

        except Exception:
            print_lg(f"[Runner] Fatal error on {name.capitalize()}:")
            print_lg(traceback.format_exc())


# ─────────────────────────────────────────────────────────────────────────────
def main() -> None:
    # Validate all existing config files first
    try:
        validate_config()
    except SystemExit:
        pass   # validator calls exit() on failure; allow it to surface

    if schedule_interval_hours > 0:
        print_lg(
            f"[Runner] Scheduled mode — running every "
            f"{schedule_interval_hours} hour(s). Press Ctrl+C to stop."
        )
        try:
            while True:
                try:
                    run_one_cycle()
                except KeyboardInterrupt:
                    print_lg("\n[Runner] Interrupted by user. Exiting.")
                    break
                except Exception:
                    print_lg("[Runner] Unexpected error in cycle:")
                    print_lg(traceback.format_exc())

                next_run = datetime.now().strftime("%Y-%m-%d %H:%M")
                print_lg(
                    f"\n[Runner] Cycle done at {next_run}. "
                    f"Next run in {schedule_interval_hours}h. Sleeping…"
                )
                time.sleep(schedule_interval_hours * 3600)
        finally:
            print_lg("\n[Runner] Closing browser…")
            try:
                driver.quit()
            except Exception:
                pass
    else:
        try:
            run_one_cycle()
        finally:
            print_lg("\n[Runner] All platforms finished. Closing browser…")
            try:
                driver.quit()
            except Exception:
                pass


if __name__ == "__main__":
    main()
