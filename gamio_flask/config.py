import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Packaged (.exe): .env and uploads live next to the program so they survive between runs.
# Normal run (python run.py): next to this file.
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _flag(name, default):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    DEBUG = _flag("FLASK_DEBUG", True)

    # --- MySQL / MariaDB (XAMPP defaults: root user, empty password) ---
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("DB_PORT", 3306))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "gamio")

    # --- Uploads ---
    UPLOAD_FOLDER = BASE_DIR / "uploads"
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20 MB
    ALLOWED_UPLOADS = {".pdf", ".docx", ".pptx"}

    # --- Launching the game from the dashboard's "Game UI" button ---
    GAME_EXE_PATH = os.environ.get("GAME_EXE_PATH", "").strip().strip('"')
    GODOT_EXE_PATH = os.environ.get("GODOT_EXE_PATH", "").strip().strip('"')
    GAME_PROJECT_PATH = os.environ.get("GAME_PROJECT_PATH", "").strip().strip('"')

    # --- AI quiz generation ---
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")

    # --- Email (OTP) ---
    EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 587))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "").replace(" ", "").strip()
    # When email is not configured (or fails), show the code on screen. Turn OFF in production.
    SHOW_DEV_CODES = _flag("SHOW_DEV_CODES", True)

    # --- OTP rules ---
    OTP_MINUTES = 10
    OTP_MAX_ATTEMPTS = 5

    # --- Server ---
    HOST = os.environ.get("HOST", "127.0.0.1")  # only this computer can reach the server (the game runs on it too)
    PORT = int(os.environ.get("PORT", 8000))  # 8000 keeps the Godot client's base_url unchanged
