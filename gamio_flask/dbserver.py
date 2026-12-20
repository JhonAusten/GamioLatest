r"""The private database: a portable MariaDB that Gamio starts and stops by itself.

Program (replaced on every update):  <install>\mariadb\bin\mariadbd.exe
Data (kept between updates):         %LOCALAPPDATA%\Gamio\db
It listens on 127.0.0.1 only, on its own port (3307), so it never clashes with XAMPP (3306)."""
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pymysql

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0     # CREATE_NO_WINDOW


class DatabaseError(Exception):
    """A problem a teacher can read; the launcher shows it in a message box."""


def _exe(base, *names):
    for name in names:
        path = Path(base) / "bin" / name
        if path.is_file():
            return path
    return None


def find_mariadb_dir(app_dir):
    """The folder that holds bin\\mariadbd.exe, or None."""
    candidates = []
    if os.environ.get("GAMIO_MARIADB_DIR"):
        candidates.append(Path(os.environ["GAMIO_MARIADB_DIR"]))
    candidates += [Path(app_dir).parent / "mariadb", Path(app_dir) / "mariadb"]
    for base in candidates:
        if _exe(base, "mariadbd.exe", "mysqld.exe", "mariadbd", "mysqld"):
            return base
    return None


def _port_open(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex((host, port)) == 0


def _connect(host, port, user, password):
    return pymysql.connect(host=host, port=port, user=user, password=password, connect_timeout=3)


def _can_login(host, port, user, password):
    try:
        _connect(host, port, user, password).close()
        return True
    except Exception:
        return False


def _tail(path, lines=12):
    try:
        return "\n".join(Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


class EmbeddedDatabase:
    def __init__(self, base, data_dir, log_dir, host, port, user, password):
        self.base = Path(base)
        self.datadir = Path(data_dir) / "db"
        self.log_dir = Path(log_dir)
        self.host, self.port, self.user, self.password = host, port, user, password
        self.process = None
        self.running = False

    def start(self):
        self.log_dir.mkdir(parents=True, exist_ok=True)
        if _port_open(self.host, self.port):
            if _can_login(self.host, self.port, self.user, self.password):
                self.running = True            # left over from a crash: just reuse it
                return
            raise DatabaseError(f"Port {self.port} is being used by another program, so Gamio's database "
                                "cannot start. Restart the computer and try again.")
        self._initialize_if_needed()
        self._launch()

    def _initialize_if_needed(self):
        if (self.datadir / "mysql").is_dir():
            return
        tool = _exe(self.base, "mariadb-install-db.exe", "mysql_install_db.exe")
        if tool is None:
            raise DatabaseError("The database program is incomplete (mariadb-install-db.exe is missing). "
                                "Please reinstall Gamio.")
        if self.datadir.exists():
            shutil.rmtree(self.datadir, ignore_errors=True)     # an interrupted first start
        self.datadir.parent.mkdir(parents=True, exist_ok=True)
        command = [str(tool), f"--datadir={self.datadir}", f"--password={self.password}"]
        try:
            result = subprocess.run(command, capture_output=True, text=True, errors="replace",
                                    timeout=240, creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise DatabaseError("Setting up the database took too long. Please try again.")
        (self.log_dir / "mariadb-setup.log").write_text(
            f"exit code {result.returncode}\n{result.stdout}\n{result.stderr}", encoding="utf-8")
        if result.returncode != 0:
            raise DatabaseError("Setting up the database failed. Details: logs folder, mariadb-setup.log")

    def _launch(self):
        exe = _exe(self.base, "mariadbd.exe", "mysqld.exe", "mariadbd", "mysqld")
        error_log = self.log_dir / "mariadb.log"
        command = [str(exe), "--no-defaults", f"--basedir={self.base}", f"--datadir={self.datadir}",
                   f"--port={self.port}", "--bind-address=127.0.0.1", f"--log-error={error_log}",
                   "--character-set-server=utf8mb4", "--collation-server=utf8mb4_general_ci",
                   "--innodb-buffer-pool-size=64M", "--max-connections=40"]
        self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        deadline = time.time() + 120
        while time.time() < deadline:
            if self.process.poll() is not None:
                raise DatabaseError("The database stopped right after starting.\n\n" + _tail(error_log))
            if _port_open(self.host, self.port) and _can_login(self.host, self.port, self.user, self.password):
                self.running = True
                return
            time.sleep(0.5)
        self.stop()
        raise DatabaseError("The database did not get ready in time. Details: logs folder, mariadb.log")

    def stop(self):
        """Clean shutdown (safe to call more than once)."""
        if not self.running and self.process is None:
            return
        try:
            with _connect(self.host, self.port, self.user, self.password) as conn:
                conn.cursor().execute("SHUTDOWN")
        except Exception:
            pass                                # the server hangs up while shutting down: expected
        deadline = time.time() + 30
        while time.time() < deadline and _port_open(self.host, self.port):
            time.sleep(0.3)
        if self.process is not None:
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.running = False