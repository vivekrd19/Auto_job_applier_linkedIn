# Author: Vivek V
# Copyright (C) 2026 Vivek V
# License: MIT License
# https://opensource.org/licenses/MIT

import subprocess
import re
import os

from modules.helpers import get_default_temp_profile, make_directories
from config.settings import run_in_background, stealth_mode, disable_extensions, safe_mode, file_name, failed_file_name, logs_folder_path, generated_resume_path
from config.questions import default_resume_path
if stealth_mode:
    import undetected_chromedriver as uc
else:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait
from modules.helpers import find_default_profile_directory, critical_error_log, print_lg
from selenium.common.exceptions import SessionNotCreatedException



def get_chrome_version() -> int | None:
    """Auto-detect installed Chrome version on Windows."""
    try:
        result = subprocess.run(
            ['reg', 'query',
             r'HKEY_CURRENT_USER\Software\Google\Chrome\BLBeacon',
             '/v', 'version'],
            capture_output=True, text=True
        )
        match = re.search(r'(\d+)\.\d+\.\d+\.\d+', result.stdout)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    try:
        paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ]
        for path in paths:
            if os.path.exists(path):
                result = subprocess.run(
                    ['wmic', 'datafile', 'where',
                     f'name="{path.replace(chr(92), chr(92)*2)}"',
                     'get', 'Version', '/value'],
                    capture_output=True, text=True
                )
                match = re.search(r'Version=(\d+)', result.stdout)
                if match:
                    return int(match.group(1))
    except Exception:
        pass
    return None


def _is_profile_locked(profile_dir: str) -> bool:
    """Return True if another Chrome process already owns this profile directory."""
    for lock_name in ("SingletonLock", "lockfile", "SingletonSocket", "SingletonCookie"):
        if os.path.exists(os.path.join(profile_dir, lock_name)):
            return True
    return False


def createChromeSession(isRetry: bool = False):
    make_directories([file_name, failed_file_name, logs_folder_path+"/screenshots", default_resume_path, generated_resume_path+"/temp"])
    options = uc.ChromeOptions() if stealth_mode else Options()
    if run_in_background:   options.add_argument("--headless")
    if disable_extensions:  options.add_argument("--disable-extensions")

    print_lg("IF YOU HAVE MORE THAN 10 TABS OPENED, PLEASE CLOSE OR BOOKMARK THEM! Or it's highly likely that application will just open browser and not do anything!")
    profile_dir = find_default_profile_directory()

    if isRetry:
        print_lg("Will login with a guest profile, browsing history will not be saved in the browser!")
        options.add_argument(f"--user-data-dir={get_default_temp_profile()}")
    elif profile_dir and not safe_mode:
        if _is_profile_locked(profile_dir):
            # Profile already in use by an open Chrome window — use temp profile
            # directly so we never open an orphan window and then a second one.
            print_lg("Chrome profile is currently in use by another window. Using a temporary profile to avoid opening two browsers.")
            options.add_argument(f"--user-data-dir={get_default_temp_profile()}")
        else:
            options.add_argument(f"--user-data-dir={profile_dir}")
    else:
        print_lg("Logging in with a guest profile, Web history will not be saved!")
        options.add_argument(f"--user-data-dir={get_default_temp_profile()}")

    if stealth_mode:
        chrome_version = get_chrome_version()
        if chrome_version:
            print_lg(f"Detected Chrome version: {chrome_version}. Using matching ChromeDriver...")
            driver = uc.Chrome(options=options, version_main=chrome_version)
        else:
            print_lg("Downloading Chrome Driver... This may take some time. Undetected mode requires download every run!")
            driver = uc.Chrome(options=options)
    else:
        driver = webdriver.Chrome(options=options)

    driver.maximize_window()
    wait = WebDriverWait(driver, 5)
    actions = ActionChains(driver)
    return options, driver, actions, wait

try:
    options, driver, actions, wait = None, None, None, None
    options, driver, actions, wait = createChromeSession()
except SessionNotCreatedException as e:
    # Safety net: profile lock check above should prevent reaching here in most
    # cases. If we do get here, quit any orphaned window before opening a new one.
    critical_error_log("Failed to create Chrome Session, retrying with guest profile", e)
    try:
        subprocess.run(["taskkill", "/F", "/IM", "chrome.exe", "/T"],
                       capture_output=True)
    except Exception:
        pass
    options, driver, actions, wait = createChromeSession(True)
except Exception as e:
    msg = 'Seems like Google Chrome is out dated. Update browser and try again! \n\n\nIf issue persists, try Safe Mode. Set, safe_mode = True in config.py \n\nPlease check GitHub discussions/support for solutions https://github.com/vivekrd19 \n                                   OR \nReach out in discord ( https://discord.gg/fFp7uUzWCY )'
    if isinstance(e, TimeoutError): msg = "Couldn't download Chrome-driver. Set stealth_mode = False in config!"
    print_lg(msg)
    critical_error_log("In Opening Chrome", e)
    from pyautogui import alert
    alert(msg, "Error in opening chrome")
    try: driver.quit()
    except NameError: exit()
