# Building the one-click installer (GamioSetup.exe)

You build it once on a Windows PC. Teachers then only run the single `GamioSetup-<version>.exe`.
They need no XAMPP, no Python and no Godot.

## What the installer puts on a teacher's PC
```
C:\Users\<teacher>\AppData\Local\Programs\Gamio\
    Gamio\        the dashboard (Gamio.exe)           started by the desktop icon
    Game\         Game.exe + python_camera\camera_bridge.exe
    mariadb\      private database program (starts and stops by itself, port 3307, this computer only)
C:\Users\<teacher>\AppData\Local\Gamio\               quizzes, students, scores, settings, logs (kept on update)
```
No administrator password is needed. A desktop icon and Start Menu items (quick start, camera test,
camera settings, data folder) are created.

## One-time setup on the build PC
1. **Python 3.12 or 3.13** from python.org. Tick "Add python.exe to PATH" and keep "tcl/tk" selected (the splash window uses it).
2. **Inno Setup 6.3+** (free): jrsoftware.org/isinfo.php
3. **Godot 4.7.1** (the same version you develop with) **and its export templates**:
   open Godot > Editor > Manage Export Templates > Download and Install. (Skip all this if you pass `--game-exe`.)
4. **Portable MariaDB**: mariadb.org/download, choose *MariaDB Server 10.11 (LTS)*, *Windows*, *x86_64*,
   package type **ZIP file**. Unzip it, open the folder inside, and copy its contents (`bin`, `lib`, `share`, ...)
   into `installer\vendor\mariadb\`. You must end up with `installer\vendor\mariadb\bin\mariadbd.exe`.
5. *(Recommended)* Microsoft Visual C++ Redistributable x64 (`vc_redist.x64.exe`, search "Microsoft Visual C++ Redistributable latest")
   saved as `installer\vendor\vc_redist.x64.exe`. The installer runs it only on PCs that lack it.

## Build
From the project folder (the one containing `gamio_flask`, `ClassroomLearningGame`, `installer`):
```
python installer\build_all.py --godot "C:\Godot\Godot_v4.7.1-stable_win64.exe"
```
It builds the dashboard, the camera program and the game, stages them, and compiles
`installer\output\GamioSetup-1.0.0.exe`. The first run installs packages and takes several minutes.
Useful options: `--version 1.1.0`, `--game-exe <path to an exported Game.exe>`, `--skip-dashboard`, `--skip-camera`, `--no-prune`.

## BEFORE giving it to teachers: test on a clean PC
The Windows-only parts could not be tested where this was written (a Linux machine). On a PC that has never had
Gamio, XAMPP or Python, check:
1. Run the installer. No password prompt. Desktop icon appears.
2. Double-click Gamio. A "Starting..." window, then the browser opens (first start about a minute). Sign up works (code on screen).
3. Menu > Quit Gamio. Task Manager shows no `Gamio.exe`, `mariadbd.exe` or `mysqld.exe` left. Start Gamio again: your account is still there.
4. Double-click Gamio twice quickly: only one dashboard, no error.
5. Dashboard > Game UI opens the game. In the game press Start camera program: both cameras show OK (or use Start Menu > Gamio > Camera test).
6. Close the game with the X: `camera_bridge.exe` disappears from Task Manager within a few seconds.
7. Run a full quiz with the two webcams and cards.
8. Reinstall over the top (same or newer version): data is kept. Uninstall: it asks whether to delete data.
9. If Windows Defender / SmartScreen complains: the installer is unsigned. More info > Run anyway, or buy a code-signing certificate.

## If something fails on a teacher's PC
Open Start Menu > Gamio > "Open Gamio data and logs folder", then `logs`: `gamio.log` (the dashboard) and `mariadb.log` (the database).

## Updating
Raise `--version`, rebuild, give teachers the new setup file. It installs over the old one and keeps their data.
