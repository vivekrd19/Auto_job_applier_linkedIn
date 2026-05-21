# Auto Job Applier - LinkedIn & Multi-Platform Bot

## Project Overview
Automated job application bot for LinkedIn (primary) and multi-platform (Indeed, Glassdoor, Naukri).
Maintained by Vivek V. Originally by Sai Vignesh Golla (AGPL); extended with multi-platform support.

## Entry Points
- `python runAiBot.py` — LinkedIn Easy Apply bot (main)
- `python runMultiPlatform.py` — Indeed/Glassdoor/Naukri bot
- `python runMultiPlatform.py --profile <name>` — run with a named profile
- `python app.py` — Flask web UI to view applied jobs history

## Key Configuration Files
All configs live in `config/` — edit these before running:

| File | Purpose |
|------|---------|
| `config/secrets.py` | LinkedIn credentials, AI provider/API key |
| `config/personals.py` | Name, phone, address, EEO answers |
| `config/search.py` | Search terms, location, filters, bad words |
| `config/settings.py` | Browser behavior, file paths, feature flags |
| `config/questions.py` | Pre-filled answers to common application questions |
| `config/platforms.py` | Indeed/Glassdoor/Naukri credentials, platform list |

## Multi-Platform Bot Architecture
- `modules/base_platform.py` — `BasePlatformBot` ABC; all bots inherit this
  - Provides: CSV logging, deduplication, captcha detection, safe Selenium wrappers, human-like typing/delays
- `modules/indeed_bot.py` — `IndeedBot(BasePlatformBot)`
- `modules/glassdoor_bot.py` — `GlassdoorBot(BasePlatformBot)`
- `modules/naukri_bot.py` — `NaukriBot(BasePlatformBot)`
- `runMultiPlatform.py` — orchestrates all platforms via `PLATFORM_REGISTRY`

## Profile System (Multi-Platform)
Create `profiles/<name>/config/` with copies of:
`personals.py`, `questions.py`, `platforms.py`, `search.py`

Run: `python runMultiPlatform.py --profile <name>`

## Output Files
- `all excels/all_applied_applications_history.csv` — LinkedIn applied jobs
- `all excels/all_failed_applications_history.csv` — LinkedIn failed jobs
- `all excels/multi_platform_applied.csv` — multi-platform applied jobs
- `all excels/multi_platform_failed.csv` — multi-platform failed jobs
- `logs/` — debug logs and screenshots

## AI Integration
Configured in `config/secrets.py` via `use_AI` and `ai_provider`.
Providers: OpenAI (`modules/ai/openaiConnections.py`), Gemini (`modules/ai/geminiConnections.py`), DeepSeek (`modules/ai/deepseekConnections.py`).
Prompts: `modules/ai/prompts.py`

## Key Modules
- `modules/open_chrome.py` — launches Chrome with Selenium (shared `driver`, `actions`, `wait`)
- `modules/helpers.py` — `print_lg`, `critical_error_log`, utility functions
- `modules/clickers_and_finders.py` — LinkedIn-specific Selenium helpers
- `modules/validator.py` — `validate_config()` — validates all config before run

## Vivek's Search Profile
- **Target roles:** Firmware/Embedded/BIOS/BLE/IoT/Driver engineering
- **Location:** United States
- **Experience:** 12 years
- **Bad words:** .NET, PHP, Ruby, CNC, US Citizen, No C2C, Embedded Programming

## Conventions
- Python 3.13 (cpython-313 pyc files confirm this)
- Selenium-based browser automation; Chrome only
- No `.env` files — credentials stored directly in `config/*.py` (not committed)
- `stealth_mode = True`, `safe_mode = True` are active defaults
- Do not add type hints or docstrings to unchanged code
