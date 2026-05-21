# Author: Vivek V
# Copyright (C) 2026 Vivek V
# License: MIT License
# https://opensource.org/licenses/MIT

'''
Glassdoor automation module.

Handles login, job search, and Easy Apply on glassdoor.com.
Inherits all shared logic from BasePlatformBot.
'''

import re
import traceback
from urllib.parse import quote_plus

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select
from selenium.common.exceptions import NoSuchElementException, TimeoutException

from modules.base_platform import BasePlatformBot
from modules.helpers import print_lg

from config.personals import first_name, last_name, phone_number, current_city
from config.questions  import (
    default_resume_path, years_of_experience,
    desired_salary, cover_letter,
)
from config.search import bad_words


class GlassdoorBot(BasePlatformBot):
    """Automates job search and Easy Apply on Glassdoor."""

    LOGIN_URL   = "https://www.glassdoor.com/profile/login_input.htm"
    SEARCH_BASE = "https://www.glassdoor.com/Job/jobs.htm"

    def __init__(self, driver, actions, wait, username: str, password: str):
        super().__init__(driver, actions, wait, "Glassdoor")
        self.username    = username
        self.password    = password
        self.resume_path = default_resume_path

    # ================================================================== #
    # Login                                                                #
    # ================================================================== #

    def login(self) -> bool:
        print_lg("[Glassdoor] Starting login…")
        try:
            self.driver.get(self.LOGIN_URL)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            self._close_popups()

            # ── Email ──────────────────────────────────────────────────
            email_field = self.safe_find(
                By.CSS_SELECTOR,
                "#inlineUserEmail, input[name='username'], input[type='email']",
                timeout=12,
            )
            if not email_field:
                print_lg("[Glassdoor] Email field not found — manual login needed.")
                input("[Glassdoor] Log in manually, then press ENTER…")
                return True

            self.human_type(email_field, self.username)
            self.random_delay(0.6, 1.5)

            # Click Continue button
            cont_btn = self.safe_find(
                By.CSS_SELECTOR,
                "button[data-test='email-form-button'], button[type='submit']",
                timeout=5,
            )
            if cont_btn:
                self.safe_click(cont_btn)
                self.random_delay(1.5, 3.0)

            if self.detect_captcha():
                self.handle_captcha()

            # ── Password ───────────────────────────────────────────────
            pwd_field = self.safe_find(
                By.CSS_SELECTOR,
                "#inlineUserPassword, input[name='password'], input[type='password']",
                timeout=10,
            )
            if not pwd_field:
                input("[Glassdoor] Enter your password manually and press ENTER…")
                return True

            self.human_type(pwd_field, self.password)
            self.random_delay(0.5, 1.2)
            pwd_field.send_keys(Keys.RETURN)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            print_lg("[Glassdoor] Login complete.")
            return True

        except Exception as e:
            print_lg(f"[Glassdoor] Login error: {e}")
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

            print_lg(f"\n[Glassdoor] ── Searching: '{term}' in '{location}' ──")
            url = (
                f"{self.SEARCH_BASE}"
                f"?sc.keyword={quote_plus(term)}&locT=N&locId=1&fromAge=7"
            )
            self.driver.get(url)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            self._close_popups()

            while 0 >= max_jobs or total_applied < max_jobs:
                cards = self._get_job_listings()
                if not cards:
                    print_lg(f"[Glassdoor] No listings found for '{term}'.")
                    break

                for card in cards:
                    if 0 < max_jobs <= total_applied:
                        break
                    try:
                        if self._process_job_card(card):
                            total_applied += 1
                        self.random_delay(1.5, 3.5)
                    except Exception as e:
                        print_lg(f"[Glassdoor] Card error: {e}")

                # ── Next page ──────────────────────────────────────────
                next_btn = self.safe_find(
                    By.CSS_SELECTOR,
                    "button[data-test='pagination-next'], li[class*='next'] a",
                    timeout=3,
                )
                if not next_btn:
                    break
                self.safe_click(next_btn)
                self.random_delay(2, 4)
                self._close_popups()

    # ------------------------------------------------------------------ #
    # Job-card processing                                                  #
    # ------------------------------------------------------------------ #

    def _get_job_listings(self) -> list:
        return self.safe_find_all(
            By.CSS_SELECTOR,
            "li[data-id], article.JobCard, [data-test='jobListing'], li.react-job-listing",
            timeout=10,
        )

    def _process_job_card(self, card) -> bool:
        try:
            # ── Job ID ────────────────────────────────────────────────
            job_id = (
                card.get_attribute("data-id")
                or card.get_attribute("data-job-id")
                or card.get_attribute("id")
                or ""
            )

            if self.is_duplicate(job_id):
                self.skipped_count += 1
                return False

            title   = self._card_text(card, "[data-test='job-title'], .job-title, a.jobLink")
            company = self._card_text(card, "[data-test='employer-name'], .employer-name")

            if self._has_bad_word(f"{title} {company}"):
                print_lg(f"[Glassdoor] Skip (bad word): {title} @ {company}")
                self.skipped_count += 1
                return False

            # ── Click card to load detail ──────────────────────────────
            self.safe_click(card)
            self.random_delay(1.5, 3.0)
            self._close_popups()

            if self.detect_captcha():
                self.handle_captcha()

            job_url = self.driver.current_url

            # ── Find Easy Apply ────────────────────────────────────────
            apply_btn = self._find_easy_apply_button()
            if not apply_btn:
                print_lg(f"[Glassdoor] Skip (no Easy Apply): {title}")
                self.skipped_count += 1
                return False

            location = self._safe_text("[data-test='location'], .location")

            return self._run_easy_apply(
                apply_btn, job_id, title, company, location, job_url
            )

        except Exception as e:
            print_lg(f"[Glassdoor] _process_job_card error: {e}")
            return False

    # ------------------------------------------------------------------ #
    # Easy Apply flow                                                      #
    # ------------------------------------------------------------------ #

    def _find_easy_apply_button(self):
        for sel in [
            "button[data-test='easyApply']",
            ".EasyApplyButton",
            "button[class*='EasyApply']",
            "[data-test='applyButton']",
        ]:
            btn = self.safe_find(By.CSS_SELECTOR, sel, timeout=3)
            if btn:
                return btn
        # XPath fallback for text-based match
        try:
            btns = self.driver.find_elements(
                By.XPATH,
                "//button[contains("
                "translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')"
                ", 'easy apply')]",
            )
            if btns:
                return btns[0]
        except Exception:
            pass
        return None

    def _run_easy_apply(
        self, apply_btn, job_id, title, company, location, job_url
    ) -> bool:
        print_lg(f"[Glassdoor] Applying: {title} @ {company}")
        try:
            self.safe_click(apply_btn)
            self.random_delay(1.5, 3.0)

            for _step in range(12):
                if self.detect_captcha():
                    self.handle_captcha()

                if self._is_submitted():
                    self.log_applied_job({
                        "Job ID": job_id, "Title": title, "Company": company,
                        "Location": location, "Job URL": job_url,
                        "Resume Used": self.resume_path,
                    })
                    return True

                self._fill_fields()
                self.upload_resume(self.resume_path)

                if not self.advance_form(
                    ["continue", "next", "review", "submit", "apply"]
                ):
                    break
                self.random_delay(1.0, 2.5)

            if self._is_submitted():
                self.log_applied_job({
                    "Job ID": job_id, "Title": title, "Company": company,
                    "Location": location, "Job URL": job_url,
                    "Resume Used": self.resume_path,
                })
                return True

            raise Exception("Application did not reach confirmation.")

        except Exception as e:
            self.log_failed_job({
                "Job ID": job_id, "Job URL": job_url,
                "Title": title, "Company": company,
                "Reason": str(e)[:300],
                "Stack Trace": traceback.format_exc()[-500:],
            })
            self._close_modal()
            return False

    def _is_submitted(self) -> bool:
        return self.page_contains(
            "application submitted",
            "you applied",
            "thank you",
            "successfully applied",
            "your application has been",
        )

    # ------------------------------------------------------------------ #
    # Form filling helpers                                                 #
    # ------------------------------------------------------------------ #

    def _fill_fields(self) -> None:
        self.fill_field_if_empty(
            "input[autocomplete='given-name'], input[name*='first']",
            first_name,
        )
        self.fill_field_if_empty(
            "input[autocomplete='family-name'], input[name*='last']",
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
        # Cover letter textarea
        self.fill_field_if_empty(
            "textarea[name*='cover'], textarea[placeholder*='cover' i]",
            cover_letter,
        )
        self._handle_selects()

    def _handle_selects(self) -> None:
        try:
            for sel_el in self.driver.find_elements(By.TAG_NAME, "select"):
                try:
                    sel = Select(sel_el)
                    current = sel.first_selected_option.text.strip().lower()
                    if current in ("", "select", "please select", "choose", "--"):
                        opts = [
                            o.text.strip()
                            for o in sel.options
                            if o.text.strip() not in ("", "--", "Select")
                        ]
                        if opts:
                            sel.select_by_visible_text(opts[0])
                            self.random_delay(0.2, 0.5)
                except Exception:
                    pass
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # Popup & modal helpers                                                #
    # ------------------------------------------------------------------ #

    def _close_popups(self) -> None:
        """Dismiss Glassdoor's login / sign-up overlay if it appears."""
        self.close_modal_buttons([
            "button[data-test='modal-close-btn']",
            "button[alt='Close']",
            ".modal_closeIcon",
            "button[aria-label='Close']",
            "[class*='CloseButton']",
            "button[class*='close-btn']",
        ])

    def _close_modal(self) -> None:
        self._close_popups()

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
