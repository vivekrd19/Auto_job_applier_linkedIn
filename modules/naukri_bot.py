# Author: Vivek V
# Copyright (C) 2026 Vivek V
# License: MIT License
# https://opensource.org/licenses/MIT

'''
Naukri.com automation module.

Handles login, job search, and Apply on naukri.com.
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
    desired_salary, notice_period,
)
from config.search import bad_words


class NaukriBot(BasePlatformBot):
    """Automates job search and Quick Apply on Naukri.com."""

    LOGIN_URL   = "https://www.naukri.com/nlogin/login"
    SEARCH_BASE = "https://www.naukri.com"

    def __init__(self, driver, actions, wait, username: str, password: str):
        super().__init__(driver, actions, wait, "Naukri")
        self.username    = username
        self.password    = password
        self.resume_path = default_resume_path

    # ================================================================== #
    # Login                                                                #
    # ================================================================== #

    def login(self) -> bool:
        print_lg("[Naukri] Starting login…")
        try:
            self.driver.get(self.LOGIN_URL)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            # ── Email ──────────────────────────────────────────────────
            email_field = self.safe_find(
                By.CSS_SELECTOR,
                "#usernameField, input[placeholder*='Email' i], input[type='email']",
                timeout=12,
            )
            if not email_field:
                input("[Naukri] Log in manually in the browser, then press ENTER…")
                return True

            self.human_type(email_field, self.username)
            self.random_delay(0.5, 1.2)

            # ── Password ───────────────────────────────────────────────
            pwd_field = self.safe_find(
                By.CSS_SELECTOR,
                "#passwordField, input[placeholder*='Password' i], input[type='password']",
                timeout=8,
            )
            if not pwd_field:
                input("[Naukri] Enter password manually, then press ENTER…")
                return True

            self.human_type(pwd_field, self.password)
            self.random_delay(0.5, 1.2)
            pwd_field.send_keys(Keys.RETURN)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            print_lg("[Naukri] Login complete.")
            return True

        except Exception as e:
            print_lg(f"[Naukri] Login error: {e}")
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

            print_lg(f"\n[Naukri] ── Searching: '{term}' in '{location}' ──")
            url = self._build_search_url(term, location)
            self.driver.get(url)
            self.random_delay(2, 4)

            if self.detect_captcha():
                self.handle_captcha()

            while 0 >= max_jobs or total_applied < max_jobs:
                cards = self._get_job_listings()
                if not cards:
                    print_lg(f"[Naukri] No listings found for '{term}'.")
                    break

                for card in cards:
                    if 0 < max_jobs <= total_applied:
                        break
                    try:
                        if self._process_job_card(card):
                            total_applied += 1
                        self.random_delay(1.5, 3.0)
                    except Exception as e:
                        print_lg(f"[Naukri] Card error: {e}")

                # ── Next page ──────────────────────────────────────────
                next_btn = self.safe_find(
                    By.CSS_SELECTOR,
                    "a[aria-label='Next'], span.ni-icon-arrow-right, a[class*='nxt']",
                    timeout=3,
                )
                if not next_btn:
                    break
                self.safe_click(next_btn)
                self.random_delay(2, 4)

    def _build_search_url(self, term: str, location: str) -> str:
        """Build a Naukri search URL from term and location strings."""
        slug     = term.lower().replace(" ", "-")
        loc_slug = re.sub(r"[^a-z0-9\-]", "", location.lower().replace(" ", "-"))
        exp      = str(years_of_experience)
        return (
            f"{self.SEARCH_BASE}/{slug}-jobs-in-{loc_slug}"
            f"?experience={exp}&sort=1"
        )

    # ------------------------------------------------------------------ #
    # Job-card processing                                                  #
    # ------------------------------------------------------------------ #

    def _get_job_listings(self) -> list:
        return self.safe_find_all(
            By.CSS_SELECTOR,
            ".srp-jobtuple-wrapper, article.jobTuple, [class*='jobTuple'], .cust-job-tuple",
            timeout=10,
        )

    def _process_job_card(self, card) -> bool:
        try:
            # ── Job ID from link href ──────────────────────────────────
            job_id  = ""
            job_url = ""
            try:
                link    = card.find_element(By.CSS_SELECTOR, "a.title, a[class*='title']")
                job_url = link.get_attribute("href") or ""
                m       = re.search(r"-(\d+)\.htm", job_url)
                if m:
                    job_id = m.group(1)
            except Exception:
                pass

            if not job_id:
                job_id = (
                    card.get_attribute("data-job-id")
                    or card.get_attribute("id")
                    or ""
                )

            if self.is_duplicate(job_id):
                self.skipped_count += 1
                return False

            title   = self._card_text(card, "a.title, a[class*='title']")
            company = self._card_text(card, "a.comp-name, [class*='comp-name']")

            if self._has_bad_word(f"{title} {company}"):
                print_lg(f"[Naukri] Skip (bad word): {title} @ {company}")
                self.skipped_count += 1
                return False

            location = self._card_text(card, "[class*='location'], span.loc", default="")

            # ── Apply button inside card ───────────────────────────────
            apply_btn = self._find_apply_button(card)
            if not apply_btn:
                print_lg(f"[Naukri] Skip (no Apply button): {title}")
                self.skipped_count += 1
                return False

            return self._run_apply(
                apply_btn, job_id, title, company, location, job_url
            )

        except Exception as e:
            print_lg(f"[Naukri] _process_job_card error: {e}")
            return False

    # ------------------------------------------------------------------ #
    # Apply flow                                                           #
    # ------------------------------------------------------------------ #

    def _find_apply_button(self, card):
        for sel in [
            "button.apply-button",
            "button[class*='apply']",
            "a[class*='apply']",
            "button[title*='Apply' i]",
        ]:
            try:
                btn = card.find_element(By.CSS_SELECTOR, sel)
                if btn.is_displayed():
                    return btn
            except NoSuchElementException:
                pass
        return None

    def _run_apply(
        self, apply_btn, job_id, title, company, location, job_url
    ) -> bool:
        print_lg(f"[Naukri] Applying: {title} @ {company}")
        try:
            self.safe_click(apply_btn)
            self.random_delay(1.5, 3.0)

            if self.detect_captcha():
                self.handle_captcha()

            # ── Quick Apply modal ──────────────────────────────────────
            modal = self.safe_find(
                By.CSS_SELECTOR,
                ".apply-modal, [class*='applyModal'], .chatbot_Drawer, [id*='apply']",
                timeout=5,
            )
            if modal:
                self._fill_fields()
                self.upload_resume(self.resume_path)
                submit_btn = self.safe_find(
                    By.CSS_SELECTOR,
                    "button[class*='submit'], button[type='submit']",
                    timeout=4,
                )
                if submit_btn:
                    self.safe_click(submit_btn)
                    self.random_delay(1.5, 3.0)

            # ── Multi-step form fallback ───────────────────────────────
            for _step in range(8):
                if self._is_submitted():
                    break
                self._fill_fields()
                self.upload_resume(self.resume_path)
                if not self.advance_form(
                    ["continue", "next", "proceed", "submit", "apply"]
                ):
                    break
                self.random_delay(1.0, 2.0)

            if self._is_submitted():
                self.log_applied_job({
                    "Job ID": job_id, "Title": title, "Company": company,
                    "Location": location, "Job URL": job_url,
                    "Resume Used": self.resume_path,
                })
                return True

            raise Exception("Application not confirmed after all steps.")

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
            "application sent",
            "applied successfully",
            "you have already applied",
            "thank you",
            "application submitted",
            "successfully applied",
        )

    # ------------------------------------------------------------------ #
    # Form filling helpers                                                 #
    # ------------------------------------------------------------------ #

    def _fill_fields(self) -> None:
        # Full name in a single field
        self.fill_field_if_empty(
            "input[placeholder*='name' i], input[name*='name']",
            f"{first_name} {last_name}",
        )
        # Separate first/last
        self.fill_field_if_empty(
            "input[autocomplete='given-name'], input[name*='first']",
            first_name,
        )
        self.fill_field_if_empty(
            "input[autocomplete='family-name'], input[name*='last']",
            last_name,
        )
        self.fill_field_if_empty(
            "input[type='tel'], input[name*='phone'], input[placeholder*='mobile' i]",
            phone_number,
        )
        self.fill_field_if_empty(
            "input[placeholder*='city' i], input[name*='city']",
            current_city,
        )
        self.fill_field_if_empty(
            "input[placeholder*='experience' i], input[name*='experience']",
            years_of_experience,
        )
        self.fill_field_if_empty(
            "input[placeholder*='notice' i], input[name*='notice']",
            str(notice_period),
        )
        self._handle_selects()

    def _handle_selects(self) -> None:
        try:
            for sel_el in self.driver.find_elements(By.TAG_NAME, "select"):
                try:
                    sel = Select(sel_el)
                    current = sel.first_selected_option.text.strip().lower()
                    if current in ("", "select", "--", "choose"):
                        opts = [
                            o.text.strip()
                            for o in sel.options
                            if o.text.strip() not in ("", "--")
                        ]
                        if opts:
                            sel.select_by_visible_text(opts[0])
                            self.random_delay(0.2, 0.5)
                except Exception:
                    pass
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # Modal helpers                                                        #
    # ------------------------------------------------------------------ #

    def _close_modal(self) -> None:
        self.close_modal_buttons([
            "button[class*='close']",
            "button[aria-label='Close']",
            ".ni-closeBtn",
            "[class*='modal-close']",
        ])

    # ------------------------------------------------------------------ #
    # Misc helpers                                                         #
    # ------------------------------------------------------------------ #

    def _card_text(self, card, selector: str, default: str = "Unknown") -> str:
        try:
            return card.find_element(By.CSS_SELECTOR, selector).text.strip() or default
        except Exception:
            return default

    def _has_bad_word(self, text: str) -> bool:
        text_lower = text.lower()
        return any(bw.lower() in text_lower for bw in bad_words)
