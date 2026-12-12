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


@bp.route("/launch-game/", methods=["POST"])
@login_required
def launch():
    global _game_process
    back = redirect(url_for("main.dashboard"))

    # The game opens on the computer that runs the dashboard, so only allow that computer.
    if request.remote_addr not in ("127.0.0.1", "::1"):
        flash("The game can only be started from the computer that runs the dashboard.", "error")
        return back

    if _game_process is not None and _game_process.poll() is None:
        flash("The game is already running. Look for its window on this computer.", "info")
        return back

    command, folder, error = resolve_game_command(current_app.config, BASE_DIR)
    if error:
        flash(error, "error")
        return back

    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        _game_process = subprocess.Popen(command, cwd=folder, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)
    except OSError as exc:
        flash(f"Could not start the game: {exc}", "error")
        return back

    flash("Starting the game... it opens in its own window.", "success")
    return back
