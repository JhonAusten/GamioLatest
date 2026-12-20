r"""Entry point of Gamio (the installed Gamio.exe, or `python launcher.py` while developing).

Double-click:  already running -> just open the browser.
               otherwise       -> start the private database, start the dashboard, open the browser.
Quit:          the dashboard menu, or Start Menu > Gamio > Quit Gamio (Gamio.exe --quit).

Developer test of the private database (does not touch your XAMPP setup), in PowerShell:
    $env:GAMIO_DATA_DIR = "D:\GamioTest"
    $env:GAMIO_MARIADB_DIR = "D:\GamioLatest\installer\vendor\mariadb"
    python launcher.py
"""
import atexit
import logging
import os
import secrets
import signal
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

from dotenv import dotenv_values

import dbserver
from paths import APP_DIR, BUNDLE_DIR, DATA_DIR, ENV_PATH, FROZEN, LOG_DIR

EMBEDDED_PORT = 3307
INSTANCE_PORT = 47653            # only used so that two copies cannot start at the same moment
QUIT_FLAG = DATA_DIR / "quit.flag"

_db = None
_cleaned = False
_instance_lock = None


# ------------------------------------------------------------------ logging and messages
def setup_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / "gamio.log"
    if log_path.exists() and log_path.stat().st_size > 2_000_000:
        log_path.replace(LOG_DIR / "gamio.old.log")
    if FROZEN or sys.stdout is None:
        # the installed program has no console window: keep a log file instead
        sys.stdout = sys.stderr = open(log_path, "a", buffering=1, encoding="utf-8")
    logging.getLogger("werkzeug").setLevel(logging.WARNING)


def say(message):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), message, flush=True)


def fatal(title, message):
    say(f"STOPPED: {message}")
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)     # error icon
        except Exception:
            pass
    sys.exit(1)


class Splash:
    """A small 'Starting Gamio...' window so the first start does not look frozen."""

    def __init__(self, text):
        self._stop = threading.Event()
        self._thread = None
        if os.environ.get("GAMIO_NO_SPLASH"):
            return
        try:
            import tkinter  # noqa: F401
        except Exception:
            return
        self._thread = threading.Thread(target=self._run, args=(text,), daemon=True)
        self._thread.start()

    def _run(self, text):
        try:
            self._show(text)
        except Exception:
            pass
        import gc
        gc.collect()    # free the window's objects here, in this thread (avoids the "Tcl_AsyncDelete" message)

    def _show(self, text):
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        width, height = 380, 120
        x = (root.winfo_screenwidth() - width) // 2
        y = (root.winfo_screenheight() - height) // 3
        root.geometry(f"{width}x{height}+{x}+{y}")
        frame = tk.Frame(root, bg="#FFFFFF", highlightbackground="#135E4B", highlightthickness=3)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text="Gamio", font=("Segoe UI", 20, "bold"), fg="#135E4B", bg="#FFFFFF").pack(pady=(14, 0))
        tk.Label(frame, text=text, font=("Segoe UI", 10), fg="#4B5563", bg="#FFFFFF").pack()
        bar = ttk.Progressbar(frame, mode="indeterminate", length=300)
        bar.pack(pady=10)
        bar.start(12)

        def check():
            if self._stop.is_set():
                root.destroy()
            else:
                root.after(200, check)

        root.after(200, check)
        root.mainloop()

    def close(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)


# ------------------------------------------------------------------ settings file (.env)
def _merge_env(text, values):
    lines, seen = [], set()
    for line in text.splitlines():
        key = line.split("=", 1)[0].strip()
        if "=" in line and not line.lstrip().startswith("#") and key in values:
            line = f"{key}={values[key]}"
            seen.add(key)
        lines.append(line)
    for key, value in values.items():
        if key not in seen:
            lines.append(f"{key}={value}")
    return "\n".join(lines) + "\n"


def ensure_env_file(embedded):
    """First run: create .env from the bundled template with fresh random secrets."""
    if ENV_PATH.exists():
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    template = BUNDLE_DIR / ".env.example"
    if not template.exists():
        template = APP_DIR / ".env.example"
    text = template.read_text(encoding="utf-8") if template.exists() else ""
    values = {"SECRET_KEY": secrets.token_hex(32), "FLASK_DEBUG": "False"}
    if embedded:
        values.update({"DB_HOST": "127.0.0.1", "DB_PORT": str(EMBEDDED_PORT), "DB_USER": "root",
                       "DB_PASSWORD": secrets.token_hex(16), "DB_NAME": "gamio"})
    ENV_PATH.write_text(_merge_env(text, values), encoding="utf-8")
    say(f"Created settings file {ENV_PATH}")


def read_port():
    env = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    return int(os.environ.get("PORT") or env.get("PORT") or 8000)


# ------------------------------------------------------------------ helpers
def port_in_use(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex((host, port)) == 0


def gamio_running(url):
    try:
        with urllib.request.urlopen(url + "/gamio-ping", timeout=3) as response:
            return b'"gamio"' in response.read()
    except Exception:
        return False


def open_browser(url):
    if not os.environ.get("GAMIO_NO_BROWSER"):
        webbrowser.open(url)


def acquire_instance_lock():
    global _instance_lock
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", INSTANCE_PORT))
    except OSError:
        sock.close()
        return False
    _instance_lock = sock          # keep it open for as long as this program runs
    return True


def cleanup():
    """Stops the private database cleanly. Safe to call more than once."""
    global _cleaned
    if _cleaned:
        return
    _cleaned = True
    if _db is not None:
        say("Stopping the database...")
        try:
            _db.stop()
        except Exception as exc:
            say(f"Database stop problem: {exc}")


# ------------------------------------------------------------------ main
def main():
    global _db

    if "--quit" in sys.argv:                       # Start Menu > Gamio > Quit Gamio
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        QUIT_FLAG.write_text("quit", encoding="utf-8")
        return

    setup_logging()
    say(f"Gamio starting. Data folder: {DATA_DIR}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if not acquire_instance_lock():
        # another copy is starting or running: wait for it, then just open the browser
        url = f"http://127.0.0.1:{read_port()}"
        for _ in range(120):
            if gamio_running(url):
                open_browser(url)
                return
            time.sleep(1)
        fatal("Gamio", "Another copy of Gamio is starting but did not finish. "
                       "Restart the computer and try again.")

    try:
        QUIT_FLAG.unlink()
    except OSError:
        pass

    base = dbserver.find_mariadb_dir(APP_DIR) if (FROZEN or os.environ.get("GAMIO_MARIADB_DIR")) else None
    embedded = base is not None
    ensure_env_file(embedded)
    env = dotenv_values(ENV_PATH)

    host = "127.0.0.1"
    port = read_port()
    url = f"http://{host}:{port}"

    if port_in_use(host, port):
        if gamio_running(url):
            say("Gamio is already running; opening the browser.")
            open_browser(url)
            return
        fatal("Gamio", f"Port {port} is being used by another program, so Gamio cannot start.\n"
                       "Close that program (or restart the computer) and try again.")

    splash = Splash("Starting... the first time can take a minute.")
    atexit.register(cleanup)
    problem = None
    try:
        if embedded:
            say("Starting the private database...")
            _db = dbserver.EmbeddedDatabase(
                base, DATA_DIR, LOG_DIR, env.get("DB_HOST") or "127.0.0.1",
                int(env.get("DB_PORT") or EMBEDDED_PORT), env.get("DB_USER") or "root",
                env.get("DB_PASSWORD") or "")
            _db.start()

        from init_db import ensure_database            # imports config, which reads .env: so only now
        say("Preparing the database tables...")
        ensure_database()

        from app import app
        from werkzeug.serving import make_server
        server = make_server(host, port, app, threaded=True)
    except dbserver.DatabaseError as exc:
        problem = ("Gamio could not start its database", str(exc))
    except RuntimeError as exc:                        # friendly messages from ensure_database()
        problem = ("Gamio could not start", str(exc).strip())
    except Exception as exc:
        import traceback
        traceback.print_exc()
        problem = ("Gamio could not start", f"{exc!r}\n\nDetails are in {LOG_DIR / 'gamio.log'}")
    if problem:
        splash.close()
        cleanup()
        fatal(*problem)

    def shutdown():
        threading.Timer(0.8, server.shutdown).start()   # a moment, so the goodbye page can be sent

    app.config["SHUTDOWN_HOOK"] = shutdown

    stop_watching = threading.Event()

    def watch_for_quit():
        while not stop_watching.wait(1):
            if QUIT_FLAG.exists():
                try:
                    QUIT_FLAG.unlink()
                except OSError:
                    pass
                say("Quit requested.")
                shutdown()
                return

    threading.Thread(target=watch_for_quit, daemon=True).start()

    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            try:
                signal.signal(getattr(signal, name), lambda *_: shutdown())
            except (ValueError, OSError):
                pass

    splash.close()
    say(f"Gamio is running at {url}")
    open_browser(url)
    try:
        server.serve_forever()
    finally:
        stop_watching.set()
        server.server_close()
        cleanup()
        say("Gamio closed.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        cleanup()