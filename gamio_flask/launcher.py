"""Entry point for the packaged Gamio.exe (also works as `python launcher.py`).

On every start it: creates .env on first run, makes sure the MySQL database and
tables exist, starts the dashboard on http://127.0.0.1:8000 and opens the browser.
"""
import secrets
import socket
import sys
import threading
import webbrowser
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent


def pause_and_exit(message, code=1):
    print(message)
    try:
        input("\nPress Enter to close this window...")
    except EOFError:
        pass
    sys.exit(code)


def ensure_env_file():
    """First run: create .env from the bundled template with a fresh random SECRET_KEY."""
    env_path = HERE / ".env"
    if env_path.exists():
        return
    template = Path(getattr(sys, "_MEIPASS", HERE)) / ".env.example"
    text = template.read_text(encoding="utf-8") if template.exists() else ""
    lines = []
    for line in text.splitlines():
        if line.startswith("SECRET_KEY="):
            line = "SECRET_KEY=" + secrets.token_hex(32)
        elif line.startswith("FLASK_DEBUG="):
            line = "FLASK_DEBUG=False"
        lines.append(line)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Created settings file: {env_path}")


def port_in_use(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex((host, port)) == 0


def main():
    ensure_env_file()

    from config import Config          # imported after .env exists
    from init_db import ensure_database

    print("Checking the database...")
    try:
        ensure_database()
    except RuntimeError as exc:
        pause_and_exit(str(exc))
    print(f"Database '{Config.DB_NAME}' is ready.")

    if port_in_use(Config.HOST, Config.PORT):
        url = f"http://127.0.0.1:{Config.PORT}"
        print(f"\nSomething is already using port {Config.PORT}.")
        print(f"If it is Gamio, it is already open here: {url}")
        print(f"To see what is using it, run in Command Prompt:  netstat -ano | findstr :{Config.PORT}")
        webbrowser.open(url)
        pause_and_exit("")

    from app import app
    url = f"http://127.0.0.1:{Config.PORT}"
    print(f"\n  Gamio is running at {url}")
    print("  Leave this window open while you use Gamio. Close it to stop the server.\n")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host=Config.HOST, port=Config.PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:  # keep the window open so the error can be read
        pause_and_exit(f"\nGamio could not start:\n{exc!r}")
