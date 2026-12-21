"""
Configuration settings for the Strick Analysis application
"""

import os
from pathlib import Path

# Base directory
BASE_DIR = Path(__file__).parent.parent

# Data directories
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
RESULTS_DIR = BASE_DIR / "results"

# Create directories if they don't exist
for directory in [DATA_DIR, LOGS_DIR, RESULTS_DIR]:
    directory.mkdir(exist_ok=True)

# Load environment variables from .env file
def load_env():
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        with open(env_file, 'r') as f:
            for line in f:
                if line.strip() and not line.startswith('#'):
                    key, value = line.strip().split('=', 1)
                    os.environ[key] = value

# Load .env file
load_env()

# API Keys configuration
THESPORTSDB_API_KEY = os.getenv('THESPORTSDB_API_KEY', None)
ALLSPORTSAPI_KEY = os.getenv('ALLSPORTSAPI_KEY', None)  # Set to None if no valid key
SPORTMONKS_API_KEY = os.getenv('SPORTMONKS_API_KEY', None)  # Set to None if no valid key
FOOTBALL_DATA_API_KEY = os.getenv('FOOTBALL_DATA_API_KEY', None)  # Set to None if no valid key

# API Configuration
API_CONFIG = {
    "enable_thesportsdb": True,  # Free API, should work
    "enable_allsportsapi": ALLSPORTSAPI_KEY is not None,
    "enable_sportmonks": SPORTMONKS_API_KEY is not None,
    "enable_football_data": FOOTBALL_DATA_API_KEY is not None,
    "timeout": 10,
    "max_retries": 2,
    "fallback_to_generated": True
}

# Logging configuration
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# Analysis settings
CONFIDENCE_THRESHOLD = 70.0
MIN_MATCHES_FOR_ANALYSIS = 5

# Email settings (for notifications)
EMAIL_ENABLED = False
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
EMAIL_ADDRESS = os.getenv('GMAIL_EMAIL', "")
EMAIL_PASSWORD = os.getenv('GMAIL_APP_PASSWORD', "")
RECIPIENT_EMAIL = os.getenv('GMAIL_EMAIL', "")

# Selenium Configuration
SELENIUM_CONFIG = {
    "headless": True,
    "window_size": "1920,1080",
    "driver_path": "chromedriver.exe",  # Place chromedriver.exe in project folder
    "page_load_timeout": 10,
    "implicit_wait": 5
}

# GUI Configuration
GUI_CONFIG = {
    "title": "Strick Analysis V.1.0",
    "geometry": "",  # Géré dynamiquement
    "bg_color": "#0a0e1a",
    "font_family": {
        "title": "Tahoma",
        "text": "Tahoma",
        "mono": "Consolas"
    },
    "colors": {
        "primary": "#00d4ff",
        "secondary": "#1a1f2e",
        "success": "#4caf50",
        "warning": "#ff9800",
        "danger": "#f44336",
        "text_light": "#ffffff",
        "text_muted": "#b0b8c8",
        "bg_dark": "#0a0e1a",
        "bg_light": "#1a1f2e"
    },
    "breakpoints": {
        "mobile": 640,
        "tablet": 1024,
        "desktop": 1280
    },
    "responsive": {
        "mobile": {
            "font_sizes": {"h1": 16, "h2": 14, "p": 10},
            "padding": 6,
            "table_columns": ["home_team", "away_team", "bet", "confidence"],
            "column_widths": {"home_team": 100, "away_team": 100, "bet": 60, "confidence": 80}
        },
        "tablet": {
            "font_sizes": {"h1": 20, "h2": 16, "p": 12},
            "padding": 10,
            "table_columns": ["home_team", "away_team", "league", "bet", "confidence"],
            "column_widths": {"home_team": 120, "away_team": 120, "league": 100, "bet": 60, "confidence": 80}
        },
        "desktop": {
            "font_sizes": {"h1": 24, "h2": 20, "p": 14},
            "padding": 12,
            "table_columns": ["home_team", "away_team", "league", "prob_under_2_5", "prob_btts", "confidence", "bet"],
            "column_widths": {"home_team": 140, "away_team": 140, "league": 130, "prob_under_2_5": 80, "prob_btts": 80, "confidence": 80, "bet": 60}
        }
    },
    "logo_path": "assets/logo.png"
}

# Analysis Configuration
ANALYSIS_CONFIG = {
    "max_matches": 20,
    "confidence_threshold": 5.0,
    # Use an absolute path inside the project's data directory to avoid FileNotFoundError
    "csv_filename": str(DATA_DIR / "Strick_Analysis_V1.0.csv")
}


# Ensure the CSV file exists in the data directory. If an older copy exists at the
# project root (or current working directory), move it into DATA_DIR. If no file
# exists, create an empty CSV with the expected headers so callers like
# pandas.read_csv won't raise FileNotFoundError.
def _ensure_csv_in_data_dir():
    import shutil
    from pathlib import Path
    import logging

    csv_name = Path(ANALYSIS_CONFIG["csv_filename"]).name
    target_path = DATA_DIR / csv_name

    # If target already exists, nothing to do
    if target_path.exists():
        # ensure flag is set to False (not created/moved now)
        ANALYSIS_CONFIG["csv_auto_created"] = False
        return str(target_path)

    # Look for the CSV in likely legacy locations (project root, cwd)
    candidates = [BASE_DIR / csv_name, Path.cwd() / csv_name]

    for cand in candidates:
        try:
            if cand.exists():
                # Move legacy CSV into data dir
                try:
                    shutil.move(str(cand), str(target_path))
                    logging.info(f"[CSV_MIGRATE] Moved {cand} -> {target_path}")
                    ANALYSIS_CONFIG["csv_auto_created"] = True
                    return str(target_path)
                except Exception as e:
                    logging.warning(f"[CSV_MIGRATE] Could not move {cand} -> {target_path}: {e}")
        except Exception:
            # Ignore permission or other path errors and continue
            continue

    # If no file found, create an empty CSV with expected headers to avoid read errors
    headers = [
        "home_team", "away_team", "match_date", "match_time", "season", "league",
        "prob_under_2_5", "prob_over_2_5", "prob_btts", "confidence", "bet", "analysis_status"
    ]

    try:
        # Write header row
        with open(target_path, 'w', encoding='utf-8', newline='') as f:
            f.write(','.join(headers) + '\n')
        logging.info(f"[CSV_CREATE] Created empty CSV with headers at {target_path}")
        ANALYSIS_CONFIG["csv_auto_created"] = True
        return str(target_path)
    except Exception as e:
        logging.error(f"[CSV_CREATE] Failed to create CSV at {target_path}: {e}")
        # As a last resort, set flag to False and return the intended path string
        ANALYSIS_CONFIG["csv_auto_created"] = False
        return str(target_path)


# Update ANALYSIS_CONFIG to the resolved path (call at import time)
ANALYSIS_CONFIG["csv_filename"] = _ensure_csv_in_data_dir()
