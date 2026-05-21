# Author: Vivek V
# Copyright (C) 2026 Vivek V
# License: MIT License
# https://opensource.org/licenses/MIT

'''
Base class for all job-platform bots.

Every platform module (indeed_bot, glassdoor_bot, naukri_bot …) inherits
from BasePlatformBot and only needs to implement:
    login()            → bool
    search_and_apply() → None

Everything else — CSV persistence, duplicate detection, captcha handling,
human-like delays, safe Selenium wrappers, and logging — lives here.
'''

import csv
import os
import re
import time
import random
import traceback
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException,
    ElementClickInterceptedException, StaleElementReferenceException,
)

from modules.helpers import print_lg, critical_error_log
from config.platforms import multi_platform_applied_file, multi_platform_failed_file

# ------------------------------------------------------------------ #
# CSV column definitions
# ------------------------------------------------------------------ #

APPLIED_COLUMNS = [
    "Platform", "Job ID", "Title", "Company", "Location", "Work Style",
    "Job URL", "Date Posted", "Date Applied", "Resume Used", "Status", "Notes",
]

FAILED_COLUMNS = [
    "Platform", "Job ID", "Job URL", "Title", "Company",
    "Date Tried", "Reason", "Stack Trace",
]


class BasePlatformBot(ABC):
    """Abstract base for all job-platform automation bots."""

    # Strings that indicate a captcha / bot-detection page.
    # Keep these specific — broad terms like "blocked"/"security check"/"access denied"
    # appear in normal page JS/CSS and cause false positives.
    CAPTCHA_SIGNALS = [
        "captcha", "recaptcha", "hcaptcha", "cf-challenge",
        "are you human", "verify you are human",
        "unusual traffic", "prove you're not a robot",
    ]

    def __init__(self, driver, actions, wait, platform_name: str):
        self.driver       = driver
        self.actions      = actions
        self.wait         = wait
        self.platform_name = platform_name

        # Counters for the run summary
        self.applied_count  = 0
        self.failed_count   = 0
        self.skipped_count  = 0

        # Load IDs of jobs already applied to (deduplication)
        self.applied_jobs = self._load_applied_job_ids()

        # Make sure output directories exist
        Path(multi_platform_applied_file).parent.mkdir(parents=True, exist_ok=True)
        Path(multi_platform_failed_file).parent.mkdir(parents=True, exist_ok=True)

    # ================================================================== #
    # Abstract interface — every platform must implement these            #
    # ================================================================== #

    @abstractmethod
    def login(self) -> bool:
        """Log in to the platform. Return True on success."""
        ...

    @abstractmethod
    def search_and_apply(self, search_terms: list, location: str, max_jobs: int) -> None:
        """Search for jobs matching the terms and apply to eligible ones."""
        ...

    # ================================================================== #
    # CSV persistence                                                      #
    # ================================================================== #

    def _load_applied_job_ids(self) -> set:
        """Return the set of job IDs already applied to on this platform."""
        applied = set()
        if not os.path.exists(multi_platform_applied_file):
            return applied
        try:
            with open(multi_platform_applied_file, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get("Platform", "").lower() == self.platform_name.lower():
                        jid = row.get("Job ID", "").strip()
                        if jid:
                            applied.add(jid)
        except Exception as e:
            print_lg(f"[{self.platform_name}] Warning: could not load applied jobs — {e}")
        print_lg(f"[{self.platform_name}] Loaded {len(applied)} previously applied job IDs.")
        return applied

    def is_duplicate(self, job_id: str) -> bool:
        """Return True if this job was already applied to."""
        return str(job_id).strip() in self.applied_jobs

    def log_applied_job(self, job_data: dict) -> None:
        """Append a successful application to the applied CSV."""
        job_data.setdefault("Platform",     self.platform_name)
        job_data.setdefault("Date Applied", datetime.now().strftime("%Y-%m-%d %H:%M"))
        job_data.setdefault("Status",       "Applied")
        self._append_to_csv(multi_platform_applied_file, APPLIED_COLUMNS, job_data)
        self.applied_jobs.add(str(job_data.get("Job ID", "")))
        self.applied_count += 1
        print_lg(
            f"[{self.platform_name}] Applied ({self.applied_count}): "
            f"{job_data.get('Title', '?')} @ {job_data.get('Company', '?')}"
        )

    def log_failed_job(self, job_data: dict) -> None:
        """Append a failed application to the failed CSV."""
        job_data.setdefault("Platform",   self.platform_name)
        job_data.setdefault("Date Tried", datetime.now().strftime("%Y-%m-%d %H:%M"))
        self._append_to_csv(multi_platform_failed_file, FAILED_COLUMNS, job_data)
        self.failed_count += 1
        print_lg(
            f"[{self.platform_name}] Failed: "
            f"{job_data.get('Title', '?')} — {job_data.get('Reason', '')}"
        )

    def _append_to_csv(self, filepath: str, columns: list, row: dict) -> None:
        file_exists = os.path.exists(filepath) and os.path.getsize(filepath) > 0
        with open(filepath, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)

    # ================================================================== #
    # Human-like behaviour                                                 #
    # ================================================================== #

    def random_delay(self, min_s: float = 1.0, max_s: float = 3.0) -> None:
        """Sleep for a random duration to mimic human pacing."""
        time.sleep(random.uniform(min_s, max_s))

    def human_type(self, element, text: str) -> None:
        """Type text one character at a time with small random pauses."""
        try:
            element.clear()
        except Exception:
            pass
        for char in str(text):
            element.send_keys(char)
            time.sleep(random.uniform(0.04, 0.13))

    # ================================================================== #
    # Captcha detection & handling                                         #
    # ================================================================== #

    def detect_captcha(self) -> bool:
        """Return True if a captcha or bot-block page is present."""
        try:
            page_src = self.driver.page_source.lower()
            return any(sig in page_src for sig in self.CAPTCHA_SIGNALS)
        except Exception:
            return False

    def handle_captcha(self) -> bool:
        """
        Alert the user and wait for manual resolution.
        Returns True once the user signals they have solved it.
        """
        print_lg(
            f"\n[{self.platform_name}] *** CAPTCHA / BLOCK DETECTED ***\n"
            f"Please solve it in the browser window."
        )
        try:
            import pyautogui
            pyautogui.alert(
                text=(
                    f"CAPTCHA detected on {self.platform_name}!\n\n"
                    "Solve it in the browser, then click OK to continue."
                ),
                title="Captcha Required",
            )
        except Exception:
            input(f"[{self.platform_name}] Solve captcha, then press ENTER to continue... ")
        self.random_delay(1, 2)
        return True

    # ================================================================== #
    # Safe Selenium wrappers                                               #
    # ================================================================== #

    def safe_find(self, by, value: str, timeout: int = 5):
        """Find an element; return None instead of raising on failure."""
        try:
            return WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((by, value))
            )
        except (TimeoutException, NoSuchElementException):
            return None

    def safe_find_all(self, by, value: str, timeout: int = 5) -> list:
        """Find all matching elements; return [] on failure."""
        try:
            return WebDriverWait(self.driver, timeout).until(
                EC.presence_of_all_elements_located((by, value))
            )
        except (TimeoutException, NoSuchElementException):
            return []

    def safe_click(self, element_or_locator, timeout: int = 5) -> bool:
        """
        Click an element or a (By, value) locator tuple.
        Scrolls into view first; returns False on any failure.
        """
        try:
            if isinstance(element_or_locator, tuple):
                el = WebDriverWait(self.driver, timeout).until(
                    EC.element_to_be_clickable(element_or_locator)
                )
            else:
                el = element_or_locator
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block:'center', behavior:'smooth'});", el
            )
            time.sleep(0.4)
            try:
                el.click()
            except ElementClickInterceptedException:
                self.driver.execute_script("arguments[0].click();", el)
            return True
        except StaleElementReferenceException:
            print_lg(f"[{self.platform_name}] Stale element on click — skipping.")
            return False
        except Exception as e:
            print_lg(f"[{self.platform_name}] Click failed: {e}")
            return False

    def fill_field_if_empty(self, css_selectors: str, value: str) -> bool:
        """
        Try each comma-separated CSS selector in turn.
        Fill the first empty field found with value.
        Returns True if a field was filled.
        """
        for sel in css_selectors.split(","):
            sel = sel.strip()
            try:
                el = self.driver.find_element(By.CSS_SELECTOR, sel)
                current = el.get_attribute("value") or ""
                if not current.strip():
                    self.human_type(el, value)
                    self.random_delay(0.2, 0.6)
                    return True
            except NoSuchElementException:
                continue
            except Exception:
                continue
        return False

    def get_text_safe(self, element, default: str = "") -> str:
        try:
            return element.text.strip() or default
        except Exception:
            return default

    def page_contains(self, *phrases: str) -> bool:
        """Return True if any of the phrases appear in the current page source."""
        try:
            src = self.driver.page_source.lower()
            return any(p.lower() in src for p in phrases)
        except Exception:
            return False

    def close_modal_buttons(self, selectors: list) -> None:
        """Try each selector and click the first close button found."""
        for sel in selectors:
            btn = self.safe_find(By.CSS_SELECTOR, sel, timeout=2)
            if btn:
                self.safe_click(btn)
                self.random_delay(0.5, 1.0)
                return

    # ================================================================== #
    # Generic multi-step form helpers                                      #
    # ================================================================== #

    def advance_form(self, button_labels: list = None) -> bool:
        """
        Click the first visible/enabled button whose text matches one of
        button_labels (case-insensitive substring match).
        Returns True if a button was clicked.
        """
        if button_labels is None:
            button_labels = ["continue", "next", "review", "submit", "apply", "proceed"]

        for label in button_labels:
            xpath = (
                f"//button[contains("
                f"translate(normalize-space(.), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')"
                f", '{label}')]"
            )
            try:
                btns = self.driver.find_elements(By.XPATH, xpath)
                for btn in btns:
                    if btn.is_displayed() and btn.is_enabled():
                        self.safe_click(btn)
                        self.random_delay(1.0, 2.5)
                        return True
            except Exception:
                pass
        return False

    def upload_resume(self, resume_path: str) -> bool:
        """Send the resume path to any visible file input. Returns True on success."""
        abs_path = os.path.abspath(resume_path)
        if not os.path.exists(abs_path):
            print_lg(f"[{self.platform_name}] Resume not found at: {abs_path}")
            return False
        try:
            inputs = self.driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
            for inp in inputs:
                try:
                    inp.send_keys(abs_path)
                    self.random_delay(1.0, 2.0)
                    print_lg(f"[{self.platform_name}] Resume uploaded.")
                    return True
                except Exception:
                    continue
        except Exception as e:
            print_lg(f"[{self.platform_name}] Resume upload error: {e}")
        return False

    # ================================================================== #
    # Run summary                                                          #
    # ================================================================== #

    def print_summary(self) -> None:
        print_lg(
            f"\n[{self.platform_name}] ── Run summary ──────────────────────\n"
            f"  Applied : {self.applied_count}\n"
            f"  Failed  : {self.failed_count}\n"
            f"  Skipped : {self.skipped_count}\n"
            f"────────────────────────────────────────"
        )
