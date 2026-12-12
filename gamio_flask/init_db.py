"""Create the database (if needed) and all tables from schema.sql.

Usage:  python init_db.py
"""
import re
import sys
from pathlib import Path

import pymysql

from config import Config


def _schema_path():
    # PyInstaller unpacks bundled files under sys._MEIPASS
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "schema.sql"

NEW_COLUMNS = [
    ("teachers", "pref_questions", "INT NOT NULL DEFAULT 15"),
    ("teachers", "pref_seconds", "INT NOT NULL DEFAULT 15"),
    ("teachers", "pref_per_turn", "INT NOT NULL DEFAULT 1"),
    ("quizzes", "seconds_per_question", "INT NOT NULL DEFAULT 15"),
    ("game_sessions", "questions_per_turn", "INT NOT NULL DEFAULT 1"),
]

def _add_missing_columns(cur):
    """Databases made by an earlier version get the new columns here (safe to run every start)."""
    for table, column, definition in NEW_COLUMNS:
        cur.execute("SELECT COUNT(*) FROM information_schema.COLUMNS "
                    "WHERE TABLE_SCHEMA=%s AND TABLE_NAME=%s AND COLUMN_NAME=%s",
                    (Config.DB_NAME, table, column))
        if cur.fetchone()[0] == 0:
            cur.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}")

def ensure_database():
    """Create the database and tables if missing. Raises RuntimeError with a friendly message."""
    try:
        conn = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT,
                               user=Config.DB_USER, password=Config.DB_PASSWORD, charset="utf8mb4",
                               autocommit=True)
    except pymysql.err.OperationalError as exc:
        raise RuntimeError(
            f"\nCould not connect to MySQL at {Config.DB_HOST}:{Config.DB_PORT} as '{Config.DB_USER}'.\n"
            "  - Open the XAMPP Control Panel and click Start next to MySQL.\n"
            "  - If you set a MySQL password, put it in the .env file (DB_PASSWORD).\n"
            f"  Details: {exc}\n")
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci")
        cur.execute(f"USE `{Config.DB_NAME}`")
        sql = _schema_path().read_text(encoding="utf-8")
        sql = re.sub(r"--[^\n]*", "", sql)  # strip comments
        for statement in sql.split(";"):
            if statement.strip():
                cur.execute(statement)
        _add_missing_columns(cur)
    conn.close()


def main():
    try:
        ensure_database()
    except RuntimeError as exc:
        raise SystemExit(str(exc))
    print(f"Database '{Config.DB_NAME}' is ready.")


if __name__ == "__main__":
    main()
