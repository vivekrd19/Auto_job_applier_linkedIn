# Author: Vivek V
# Copyright (C) 2026 Vivek V
# License: MIT License
# https://opensource.org/licenses/MIT

'''
Indeed automation module.

Handles login, job search, and Easy Apply on indeed.com.
Inherits all CSV logging, duplicate detection, captcha handling,
human-like delays, and safe Selenium wrappers from BasePlatformBot.
'''

import os
import re
import traceback
from datetime import datetime
from urllib.parse import quote_plus

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select
from selenium.common.exceptions import NoSuchElementException, TimeoutException

from modules.base_platform import BasePlatformBot
from modules.helpers import print_lg

# Personal / application config (reused from existing project)
from config.personals  import first_name, last_name, phone_number, current_city
from config.questions  import (
    default_resume_path, years_of_experience,
    require_visa, desired_salary, us_citizenship, cover_letter,
)
from config.search     import bad_words, current_experience
from config.platforms  import indeed_easy_apply_only, indeed_max_retries


INDEED_LOG_PATH = "logs/indeed_log.txt"


class IndeedBot(BasePlatformBot):
    """Automates job search and Easy Apply on Indeed."""

    LOGIN_URL   = "https://secure.indeed.com/auth"
    SEARCH_BASE = "https://www.indeed.com/jobs"

    def __init__(self, driver, actions, wait, username: str, password: str):
        super().__init__(driver, actions, wait, "Indeed")
        self.username    = username
        self.password    = password
        self.resume_path = default_resume_path

    # ================================================================== #
    # Login                                                                #
    # ================================================================== #

    def login(self) -> bool:
        print_lg("[Indeed] Starting login…")
        try:
            self.driver.get(self.LOGIN_URL)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            # ── Email ──────────────────────────────────────────────────
            email_field = self.safe_find(
                By.CSS_SELECTOR,
                "input[type='email'], input[name='__email'], #login-email-input",
                timeout=12,
            )
            if not email_field:
                print_lg("[Indeed] Email field not found — falling back to manual login.")
                input("[Indeed] Log in manually in the browser, then press ENTER…")
                return True

            self.human_type(email_field, self.username)
            self.random_delay(0.6, 1.5)

            # Click Continue / Submit
            for sel in [
                "#login-submit-button",
                "button[data-tn-element='auth-page-google-sign-in']",
                "button[type='submit']",
            ]:
                btn = self.safe_find(By.CSS_SELECTOR, sel, timeout=3)
                if btn and self.safe_click(btn):
                    break
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()
                self.random_delay(1, 2)

            # ── Google OAuth bypass ────────────────────────────────────
            # Indeed sometimes redirects Google-linked accounts to an OAuth
            # page ("Continue with Google"). Click "Sign in with a code instead"
            # to get back to a code-based flow we can handle.
            try:
                links = self.driver.find_elements(By.TAG_NAME, "a")
                for link in links:
                    if "sign in with a code" in link.text.lower():
                        print_lg("[Indeed] Google OAuth page detected — clicking 'Sign in with a code instead'…")
                        self.safe_click(link)
                        self.random_delay(2, 3)
                        break
            except Exception:
                pass

            # ── Password ───────────────────────────────────────────────
            pwd_field = self.safe_find(
                By.CSS_SELECTOR,
                "input[type='password'], #login-password-input",
                timeout=8,
            )
            if not pwd_field:
                print_lg("[Indeed] Password field not found — check your terminal and complete login manually.")
                input("[Indeed] Complete login in the browser (enter code if prompted), then press ENTER here…")
                return True

            self.human_type(pwd_field, self.password)
            self.random_delay(0.5, 1.2)
            pwd_field.send_keys(Keys.RETURN)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            # Verify — three-signal check
            if self._verify_login():
                print_lg("[Indeed] Login verified successfully.")
                return True

            # Additional verification (email code, 2FA, etc.)
            print_lg("[Indeed] Additional verification may be required.")
            input("[Indeed] Complete any extra verification, then press ENTER…")
            return True

        except Exception as e:
            print_lg(f"[Indeed] Login error: {e}")
            return False

    # ================================================================== #
    # Search & Apply                                                       #
    # ================================================================== #

    def search_and_apply(
        self,
        search_terms: list,
        location: str,
        max_jobs: int = 50,
    ) -> None:

        total_applied = 0

        for term in search_terms:
            if 0 < max_jobs <= total_applied:
                break

            print_lg(f"\n[Indeed] ── Searching: '{term}' in '{location}' ──")
            url = (
                f"{self.SEARCH_BASE}"
                f"?q={quote_plus(term)}&l={quote_plus(location)}"
                f"&sort=date&fromage=7"
            )
            self.driver.get(url)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            while 0 >= max_jobs or total_applied < max_jobs:
                jobs = self._get_job_listings()
                if not jobs:
                    print_lg(f"[Indeed] No job cards found for '{term}'.")
                    break

                for card in jobs:
                    if 0 < max_jobs <= total_applied:
                        break
                    try:
                        if self._process_job_card(card, term):
                            total_applied += 1
                        self.random_delay(1.5, 3.5)
                    except Exception as e:
                        print_lg(f"[Indeed] Card error: {e}")

                # ── Next page ──────────────────────────────────────────
                next_btn = self.safe_find(
                    By.CSS_SELECTOR,
                    "a[data-testid='pagination-page-next'], a[aria-label='Next Page']",
                    timeout=3,
                )
                if not next_btn:
                    break
                self.safe_click(next_btn)
                self.random_delay(2, 4)

    # ------------------------------------------------------------------ #
    # Job-card processing                                                  #
    # ------------------------------------------------------------------ #

    def _get_job_listings(self) -> list:
        return self.safe_find_all(
            By.CSS_SELECTOR,
            "[data-jk], .job_seen_beacon, .resultContent",
            timeout=10,
        )

    def _process_job_card(self, card, search_term: str) -> bool:
        """Click a card, check eligibility, apply. Returns True if applied."""
        try:
            # ── Job ID ────────────────────────────────────────────────
            job_id = (
                card.get_attribute("data-jk")
                or card.get_attribute("id")
                or ""
            )

            if self.is_duplicate(job_id):
                self.skipped_count += 1
                return False

            # ── Title & Company (from card) ───────────────────────────
            title   = self._card_text(card, "[data-testid='jobTitle'] span, h2.jobTitle span")
            company = self._card_text(card, "[data-testid='company-name'], .companyName")

            # ── Bad-word filter ───────────────────────────────────────
            if self._has_bad_word(f"{title} {company}"):
                print_lg(f"[Indeed] Skip (bad word): {title} @ {company}")
                self.skipped_count += 1
                return False

            # ── Open job detail ───────────────────────────────────────
            try:
                link = card.find_element(
                    By.CSS_SELECTOR, "h2.jobTitle a, [data-testid='jobTitle'] a"
                )
                self.safe_click(link)
            except NoSuchElementException:
                self.safe_click(card)
            self.random_delay(1.5, 3.0)

            if self.detect_captcha():
                self.handle_captcha()

            job_url = self.driver.current_url

            # ── Find Easy Apply button ────────────────────────────────
            apply_btn = self._find_apply_button()
            if not apply_btn:
                if indeed_easy_apply_only:
                    print_lg(f"[Indeed] Skip (no Easy Apply): {title} @ {company}")
                    self.skipped_count += 1
                return False

            # ── Location from detail panel ────────────────────────────
            location = self._safe_text(
                "[data-testid='job-location'], .companyLocation"
            )

            for attempt in range(1, indeed_max_retries + 1):
                is_final = (attempt == indeed_max_retries)
                result = self._run_easy_apply(
                    apply_btn, job_id, title, company, location, job_url,
                    attempt=attempt, max_attempts=indeed_max_retries,
                    is_final_attempt=is_final,
                )
                if result:
                    return True
                if not is_final:
                    print_lg(f"[Indeed] Attempt {attempt}/{indeed_max_retries} failed — retrying…")
                    self.random_delay(2, 5)
                    apply_btn = self._find_apply_button()
                    if not apply_btn:
                        break
            return False

        except Exception as e:
            print_lg(f"[Indeed] _process_job_card error: {e}")
            return False

    # ------------------------------------------------------------------ #
    # Easy Apply flow                                                      #
    # ------------------------------------------------------------------ #

    def _find_apply_button(self):
        for sel in [
            "[data-indeed-apply-widget] button",
            ".jobsearch-IndeedApplyButton-newDesign",
            "button[data-testid='indeedApplyButton']",
            "span.indeed-apply-widget button",
            "button.indeed-apply-button",
            "button#indeedApplyButton",
        ]:
            btn = self.safe_find(By.CSS_SELECTOR, sel, timeout=3)
            if btn:
                return btn
        return None

    def _run_easy_apply(
        self, apply_btn, job_id, title, company, location, job_url,
        attempt: int = 1, max_attempts: int = 1, is_final_attempt: bool = True,
    ) -> bool:
        print_lg(f"[Indeed] Applying (attempt {attempt}/{max_attempts}): {title} @ {company}")
        try:
            self.safe_click(apply_btn)
            self.random_delay(1.5, 3.0)

            for _step in range(12):
                if self.detect_captcha():
                    self.handle_captcha()

                if self._is_submitted():
                    self._log_attempt(
                        "APPLIED", job_id, title, company, location, job_url,
                        attempt, max_attempts,
                    )
                    self.log_applied_job({
                        "Job ID": job_id, "Title": title, "Company": company,
                        "Location": location, "Job URL": job_url,
                        "Resume Used": self.resume_path,
                    })
                    return True

                self._fill_fields()
                self.upload_resume(self.resume_path)

                if not self.advance_form(
                    ["continue", "next", "review your application",
                     "submit your application", "submit", "apply"]
                ):
                    break
                self.random_delay(1.0, 2.5)

            # Final check
            if self._is_submitted():
                self._log_attempt(
                    "APPLIED", job_id, title, company, location, job_url,
                    attempt, max_attempts,
                )
                self.log_applied_job({
                    "Job ID": job_id, "Title": title, "Company": company,
                    "Location": location, "Job URL": job_url,
                    "Resume Used": self.resume_path,
                })
                return True

            raise Exception("Application did not reach confirmation page.")

        except Exception as e:
            if is_final_attempt:
                self._log_attempt(
                    "FAILED", job_id, title, company, location, job_url,
                    attempt, max_attempts, notes=str(e)[:200],
                )
                self.log_failed_job({
                    "Job ID": job_id, "Job URL": job_url,
                    "Title": title, "Company": company,
                    "Reason": str(e)[:300],
                    "Stack Trace": traceback.format_exc()[-500:],
                })
            else:
                self._log_attempt(
                    "RETRY", job_id, title, company, location, job_url,
                    attempt, max_attempts, notes=str(e)[:200],
                )
            self._close_modal()
            return False

    def _verify_login(self) -> bool:
        """Three-signal check: URL path, absence of auth/login page, presence of indeed.com."""
        url = self.driver.current_url
        if "auth" in url or "login" in url:
            return False
        if self.page_contains("sign in", "log in"):
            return False
        return "indeed.com" in url

    def _log_attempt(
        self,
        status: str,
        job_id: str,
        title: str,
        company: str,
        location: str,
        job_url: str,
        attempt: int,
        max_attempts: int,
        notes: str = "",
    ) -> None:
        """Append a timestamped line to logs/indeed_log.txt."""
        os.makedirs("logs", exist_ok=True)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = (
            f"[{ts}] [{status}] Attempt {attempt}/{max_attempts} | "
            f"{title} @ {company} ({location}) | {job_url}"
        )
        if notes:
            line += f" | {notes}"
        try:
            with open(INDEED_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception as e:
            print_lg(f"[Indeed] Log write error: {e}")

    def _is_submitted(self) -> bool:
        return self.page_contains(
            "your application was sent",
            "application submitted",
            "successfully applied",
            "thank you for applying",
            "application complete",
            "you've applied",
        )

    # ------------------------------------------------------------------ #
    # Form filling helpers                                                 #
    # ------------------------------------------------------------------ #

    def _fill_fields(self) -> None:
        self.fill_field_if_empty(
            "input[autocomplete='given-name'], input[name*='firstName'], #input-applicant\\.name\\.firstName",
            first_name,
        )
        self.fill_field_if_empty(
            "input[autocomplete='family-name'], input[name*='lastName'], #input-applicant\\.name\\.lastName",
            last_name,
        )
        self.fill_field_if_empty(
            "input[type='tel'], input[name*='phone'], input[autocomplete='tel']",
            phone_number,
        )
        self.fill_field_if_empty(
            "input[name*='city'], input[placeholder*='city' i]",
            current_city,
        )
        self.fill_field_if_empty(
            "input[name*='experience'], input[placeholder*='years' i]",
            years_of_experience,
        )
        self._handle_selects()

    def _handle_selects(self) -> None:
        """Pick the first non-placeholder option for unset <select> elements."""
        try:
            for sel_el in self.driver.find_elements(By.TAG_NAME, "select"):
                try:
                    sel = Select(sel_el)
                    current = sel.first_selected_option.text.strip().lower()
                    if current in ("", "select", "please select", "choose", "--", "none"):
                        opts = [
                            o.text.strip()
                            for o in sel.options
                            if o.text.strip() not in ("", "--", "Select", "None")
                        ]
                        if opts:
                            sel.select_by_visible_text(opts[0])
                            self.random_delay(0.2, 0.5)
                except Exception:
                    pass
        except Exception:
            pass

    def _close_modal(self) -> None:
        self.close_modal_buttons([
            "button[aria-label='close']",
            "button[aria-label='Close']",
            ".icl-CloseButton",
            "button.css-yi9opu",
            "button[data-testid='modal-close-btn']",
        ])

    # ------------------------------------------------------------------ #
    # Misc helpers                                                         #
    # ------------------------------------------------------------------ #

    def _card_text(self, card, selector: str, default: str = "Unknown") -> str:
        try:
            return card.find_element(By.CSS_SELECTOR, selector).text.strip() or default
        except Exception:
            return default

    def _safe_text(self, selector: str, default: str = "") -> str:
        el = self.safe_find(By.CSS_SELECTOR, selector, timeout=3)
        return el.text.strip() if el else default

    def _has_bad_word(self, text: str) -> bool:
        text_lower = text.lower()
        return any(bw.lower() in text_lower for bw in bad_words)
