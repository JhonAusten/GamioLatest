"""The dashboard's "Game UI" button: starts the Godot game on THIS computer."""
import subprocess
import sys
from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, request, url_for

from config import BASE_DIR
from security import login_required

bp = Blueprint("game", __name__)

_game_process = None   # the game we started, so a second click does not open a second copy

NOT_SET_UP = ("The game is not set up yet. In the .env file next to the dashboard, set GAME_EXE_PATH to the "
              "exported game (for example GAME_EXE_PATH=D:\\gamio 1.2\\Game\\Game.exe), or set GODOT_EXE_PATH "
              "and GAME_PROJECT_PATH to run it from Godot. Then restart the dashboard.")

# Where an exported game is looked for when nothing is configured.
_AUTO_FOLDERS = ("Game", "../Game")
_AUTO_NAMES = ("Game.exe", "ClassroomLearningGame.exe", "Game")


def _find_godot(raw):
    """Accepts the Godot .exe itself, or the folder it was unzipped into (a common mix-up: the zip is
    named Godot_...win64.exe.zip, so Windows makes a FOLDER called Godot_...win64.exe).
    Returns (path or None, problem message)."""
    if not raw:
        return None, "GODOT_EXE_PATH is empty."
    path = Path(raw)
    if path.is_file():
        return path, ""
    if path.is_dir():
        exes = sorted(x for x in path.glob("*.exe") if "console" not in x.name.lower())
        godot_like = [x for x in exes if x.name.lower().startswith("godot")] or exes
        if godot_like:
            return godot_like[0], ""
        return None, f"GODOT_EXE_PATH is a folder with no Godot program inside it: {raw}"
    if not raw.lower().endswith(".exe") and Path(raw + ".exe").is_file():
        return Path(raw + ".exe"), ""
    hint = ""
    if path.parent.is_dir():
        near = sorted(x.name + (" (folder)" if x.is_dir() else "") for x in path.parent.iterdir()
                      if "godot" in x.name.lower())[:5]
        if near:
            hint = " Found in that folder: " + ", ".join(near) + "."
    return None, f"GODOT_EXE_PATH does not point to Godot: {raw}.{hint}"


def resolve_game_command(config, base_dir):
    """Returns (command_list, working_folder, error). error is "" when a command was found."""
    exe = config.get("GAME_EXE_PATH", "")
    if exe:
        path = Path(exe)
        if not path.is_file():
            return None, None, f"GAME_EXE_PATH points to a file that does not exist: {exe}"
        return [str(path)], str(path.parent), ""

    godot, project = config.get("GODOT_EXE_PATH", ""), config.get("GAME_PROJECT_PATH", "")
    if godot or project:
        godot_path, problem = _find_godot(godot)
        if godot_path is None:
            return None, None, problem
        if not (Path(project) / "project.godot").is_file():
            return None, None, f"GAME_PROJECT_PATH must be the folder that contains project.godot: {project or '(empty)'}"
        return [str(godot_path), "--path", project], project, ""

    for folder in _AUTO_FOLDERS:
        for name in _AUTO_NAMES:
            candidate = (Path(base_dir) / folder / name).resolve()
            if candidate.is_file():
                return [str(candidate)], str(candidate.parent), ""
    return None, None, NOT_SET_UP

GAME_WINDOW_TITLE = "Classroom Learning Game"   # the game's window title (the Godot project name)


def _win_api():
    """Windows only: the few window functions we need, with 64-bit-safe types."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.BringWindowToTop.argtypes = [wintypes.HWND]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    return user32


def _find_game_window():
    """Windows only: the handle of the open game window (however it was started), or None."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    user32 = _win_api()
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length:
                title = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, title, length + 1)
                cls = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, cls, 256)
                # a File Explorer window for a folder with the same name is not the game
                if title.value.startswith(GAME_WINDOW_TITLE) and cls.value != "CabinetWClass":
                    found.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    return found[0] if found else None


def _bring_to_front(hwnd):
    """Windows only: restore the window if it is minimized and bring it in front of the browser."""
    import ctypes
    user32 = _win_api()
    kernel32 = ctypes.windll.kernel32
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)   # SW_RESTORE
    # Windows only lets the program you are working in take the focus, so borrow the input
    # state of the window in front (the browser) for a moment.
    foreground = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    this_thread = kernel32.GetCurrentThreadId()
    attached = bool(fg_thread and fg_thread != this_thread
                    and user32.AttachThreadInput(this_thread, fg_thread, True))
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(this_thread, fg_thread, False)

def start_game():
    """Starts the game on this computer. Returns (message, category) for flash()."""
    global _game_process

    # The game opens on the computer that runs the dashboard, so only allow that computer.
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return "The game can only be started from the computer that runs the dashboard.", "error"

    hwnd = _find_game_window()   # already open (even if it was started some other way)? bring it in front
    if hwnd:
        try:
            _bring_to_front(hwnd)
        except Exception:
            pass                 # worst case the taskbar button flashes; the game is still open
        return "The game is already open. Switching to it...", "info"
    if _game_process is not None and _game_process.poll() is None:
        return "The game is still opening. Look for its window on this computer.", "info"

    command, folder, error = resolve_game_command(current_app.config, BASE_DIR)
    if error:
        return error, "error"

    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        _game_process = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
    except OSError as exc:
        return f"Could not start the game: {exc}", "error"
    return "Opening the game... it appears in its own window.", "success"


@bp.route("/launch-game/", methods=["POST"])
@login_required
def launch():
    message, category = start_game()
    flash(message, category)
    return redirect(url_for("main.dashboard"))