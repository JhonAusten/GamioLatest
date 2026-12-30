"""Where Gamio keeps things.
Installed:      program in ...\Programs\Gamio\Gamio, data in %LOCALAPPDATA%\Gamio
Developer run:  everything stays in the project folder (or in GAMIO_DATA_DIR, for safe testing)."""
import os
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    APP_DIR = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))      # templates, schema.sql, .env.example
    _default_data = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Gamio"
else:
    APP_DIR = Path(__file__).resolve().parent
    BUNDLE_DIR = APP_DIR
    _default_data = APP_DIR

DATA_DIR = Path(os.environ.get("GAMIO_DATA_DIR") or _default_data)
ENV_PATH = DATA_DIR / ".env"
LOG_DIR = DATA_DIR / "logs"