"""Builds GamioSetup.exe, the one-click installer for teachers.

Run on WINDOWS from the project folder (the one that holds gamio_flask, ClassroomLearningGame, installer):
    python installer\\build_all.py --godot "C:\\Godot\\Godot_v4.7.1-stable_win64.exe"

One-time requirements on the build PC (details in installer\\README_BUILD.md):
    Python 3.12/3.13, Godot 4.7.1 + its export templates, Inno Setup 6.3+,
    the portable MariaDB zip unzipped into installer\\vendor\\mariadb, (optional) vc_redist.x64.exe in installer\\vendor.

Steps: 1 dashboard (PyInstaller)  2 camera program (PyInstaller)  3 game (Godot export)
       4 stage everything in installer\\build\\stage   5 compile installer\\output\\GamioSetup-<version>.exe
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WINDOWS = sys.platform == "win32"
BUILD = HERE / "build"


def say(message):
    print(f"\n=== {message}", flush=True)


def run(command, cwd=None):
    print("   $", " ".join(str(c) for c in command), flush=True)
    result = subprocess.run([str(c) for c in command], cwd=cwd)
    if result.returncode != 0:
        sys.exit(f"\nFAILED (exit code {result.returncode}): {' '.join(str(c) for c in command)}")


def python_for_build(use_current):
    """A Python that has every package the build needs (a private venv, created on first use)."""
    if use_current:
        return Path(sys.executable)
    venv = BUILD / "venv"
    python = venv / ("Scripts/python.exe" if WINDOWS else "bin/python")
    if not python.exists():
        say("Creating the build environment (first time only)")
        run([sys.executable, "-m", "venv", venv])
    say("Installing build packages")
    run([python, "-m", "pip", "install", "--upgrade", "pip"])
    run([python, "-m", "pip", "install", "-r", ROOT / "gamio_flask" / "requirements.txt",
         "-r", ROOT / "ClassroomLearningGame" / "python_camera" / "requirements.txt", "pyinstaller"])
    return python


def prune_mariadb(folder):
    """Removes parts of the portable MariaDB that a classroom PC never needs (saves ~half the size)."""
    removed = 0
    for name in ("include", "docs", "mysql-test", "sql-bench", "data", "debug", "support-files"):
        target = folder / name
        if target.is_dir():
            shutil.rmtree(target)
            removed += 1
    for pattern in ("**/*.pdb", "**/*.lib", "bin/*test*", "bin/mysql_embedded*", "bin/*-test*"):
        for path in folder.glob(pattern):
            if path.is_file():
                path.unlink()
                removed += 1
    return removed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="1.0.0", help="version shown in the installer")
    ap.add_argument("--godot", default=os.environ.get("GODOT_EXE", ""), help="path to the Godot 4.7.1 executable (or set GODOT_EXE)")
    ap.add_argument("--iscc", default="", help="path to ISCC.exe (Inno Setup compiler); found automatically if installed normally")
    ap.add_argument("--mariadb", default=str(HERE / "vendor" / "mariadb"), help="folder with the portable MariaDB (bin\\mariadbd.exe ...)")
    ap.add_argument("--game-exe", default="", help="use an already exported Game.exe instead of exporting with Godot")
    ap.add_argument("--skip-dashboard", action="store_true")
    ap.add_argument("--skip-camera", action="store_true")
    ap.add_argument("--skip-game", action="store_true")
    ap.add_argument("--skip-mariadb", action="store_true", help="developer/testing only: stage without the database program")
    ap.add_argument("--no-installer", action="store_true", help="stop after staging (the only choice on non-Windows)")
    ap.add_argument("--no-prune", action="store_true", help="copy the whole MariaDB folder")
    ap.add_argument("--current-python", action="store_true", help="use this Python instead of a private venv (testing)")
    args = ap.parse_args()

    stage = BUILD / "stage"
    dist = BUILD / "dist"
    work = BUILD / "work"
    gamio_dir = ROOT / "gamio_flask"
    cam_dir = ROOT / "ClassroomLearningGame" / "python_camera"
    godot_project = ROOT / "ClassroomLearningGame" / "godot_project"

    # ---- check what is needed before the slow steps
    problems = []
    if args.game_exe and not Path(args.game_exe).is_file():
        problems.append(f"--game-exe file not found: {args.game_exe}")
    if not args.skip_game and not args.game_exe:
        if not args.godot or not Path(args.godot).is_file():
            problems.append("Godot not found. Pass --godot <path to Godot_v4.7.1-stable_win64.exe> (or set GODOT_EXE).")
    if not args.skip_mariadb:
        base = Path(args.mariadb)
        if not any((base / "bin" / n).is_file() for n in ("mariadbd.exe", "mysqld.exe", "mariadbd", "mysqld")):
            problems.append(f"Portable MariaDB not found in {base}. Download the Windows ZIP from mariadb.org (10.11 LTS), "
                            "unzip it, and put its contents (bin, lib, share ...) in that folder. See README_BUILD.md.")
    iscc = args.iscc
    if not args.no_installer:
        if not WINDOWS:
            problems.append("The installer can only be compiled on Windows. Use --no-installer to stop after staging.")
        elif not iscc:
            for candidate in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "") + "\\Programs"):
                path = Path(candidate) / "Inno Setup 6" / "ISCC.exe"
                if path.is_file():
                    iscc = str(path)
                    break
            if not iscc:
                problems.append("Inno Setup 6 not found. Install it from jrsoftware.org/isinfo.php (free), or pass --iscc <path>.")
    if problems:
        sys.exit("\nCannot start:\n  - " + "\n  - ".join(problems))

    python = python_for_build(args.current_python)
    BUILD.mkdir(exist_ok=True)
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)

    # ---- 1. dashboard
    if not args.skip_dashboard:
        say("1/5  Dashboard (Gamio.exe)")
        run([python, "-m", "PyInstaller", "gamio.spec", "--noconfirm", "--clean",
             "--distpath", dist / "dashboard", "--workpath", work / "dashboard"], cwd=gamio_dir)
    shutil.copytree(dist / "dashboard" / "Gamio", stage / "Gamio")

    # ---- 2. camera program
    game_stage = stage / "Game"
    game_stage.mkdir()
    if not args.skip_camera:
        say("2/5  Camera program (camera_bridge.exe)")
        run([python, "-m", "PyInstaller", "camera_bridge.spec", "--noconfirm", "--clean",
             "--distpath", dist / "camera", "--workpath", work / "camera"], cwd=cam_dir)
    shutil.copytree(dist / "camera" / "camera_bridge", game_stage / "python_camera")
    shutil.copyfile(cam_dir / "camera_config.json", game_stage / "python_camera" / "camera_config.json")

    # ---- 3. game
    if args.game_exe:
        say("3/5  Game (using the prebuilt Game.exe you gave)")
        shutil.copyfile(args.game_exe, game_stage / "Game.exe")
    elif not args.skip_game:
        say("3/5  Game (Godot export)")
        for _ in range(2):   # the first pass imports the assets
            subprocess.run([args.godot, "--headless", "--path", str(godot_project), "--import"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        run([args.godot, "--headless", "--path", godot_project, "--export-release", "Windows Desktop",
             game_stage / "Game.exe"])
        if not (game_stage / "Game.exe").is_file():
            sys.exit("\nThe game was not exported. Install the export templates in Godot "
                     "(Editor > Manage Export Templates) and run again.")
    else:
        sys.exit("\nNo game to stage: give --godot or --game-exe.")

    # ---- 4. stage
    say("4/5  Staging")
    if not args.skip_mariadb:
        shutil.copytree(args.mariadb, stage / "mariadb")
        if not args.no_prune:
            print("   pruned", prune_mariadb(stage / "mariadb"), "unneeded items from MariaDB")
    shutil.copyfile(HERE / "README_TEACHER.txt", stage / "README_TEACHER.txt")
    size = sum(f.stat().st_size for f in stage.rglob("*") if f.is_file()) / 1e6
    print(f"   staged {size:,.0f} MB in {stage}")

    # ---- 5. installer
    if args.no_installer:
        say("5/5  Skipped (--no-installer). Everything is ready in " + str(stage))
        return
    say("5/5  Compiling the installer")
    run([iscc, f"/DAppVersion={args.version}", f"/DStage={stage}", "gamio.iss"], cwd=HERE)
    out = HERE / "output" / f"GamioSetup-{args.version}.exe"
    print(f"\nDONE: {out}  ({out.stat().st_size / 1e6:,.0f} MB)\nCopy that single file to the teachers' computers.")


if __name__ == "__main__":
    main()
