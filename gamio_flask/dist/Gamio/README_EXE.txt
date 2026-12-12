GAMIO DASHBOARD (Gamio.exe)
===========================

Before you start
  1. Open the XAMPP Control Panel and click Start next to MySQL.
     (Gamio.exe does NOT contain a database. It needs MySQL running.)

Start Gamio
  2. Double-click Gamio.exe. A black window opens and your browser opens to
     http://127.0.0.1:8000
     The first start creates the database and a settings file called ".env"
     next to Gamio.exe.
  3. Leave the black window open while you use Gamio. Close it to stop.

Game UI button (dashboard, top right)
  The button starts the game on THIS computer. Tell Gamio where the game is, in ".env":
    GAME_EXE_PATH=D:\gamio 1.2\Game\Game.exe        (the exported game), or, while developing:
    GODOT_EXE_PATH=C:\Godot\Godot_v4.7.1-stable_win64.exe
    GAME_PROJECT_PATH=D:\gamio 1.2\ClassroomLearningGame\godot_project
  If you leave both empty, Gamio also looks for  Game\Game.exe  next to (or one folder above) Gamio.exe.
  Restart Gamio.exe after changing .env. Clicking the button twice does not open two games.

Quizzes page (menu > Quizzes)
  Edit    open the quiz: change its name, move it between Preschool and Elementary, fix questions.
  Delete  remove a quiz you do not want (asks first). This also removes its questions and the
          recorded scores for that quiz. Students keep their points and badges.
  Quizzes that were uploaded but never published show a "Draft" tag, so you can delete leftovers.

Settings (the ".env" file next to Gamio.exe, open it with Notepad)
  GEMINI_API_KEY      your Google AI key (needed for AI quiz generation)
  EMAIL_HOST_USER / EMAIL_HOST_PASSWORD   Gmail + app password for real OTP emails
  SHOW_DEV_CODES      True shows the OTP code on screen when email is not set up
  DB_PASSWORD         only if you gave MySQL a password
  Restart Gamio.exe after changing .env.

Moving to another computer
  Copy the whole "Gamio" folder (not just Gamio.exe). Uploaded lesson files are in
  the "uploads" folder next to it. Quizzes, students and scores live in MySQL, not in
  this folder.

If something goes wrong
  - "Could not connect to MySQL": start MySQL in XAMPP.
  - "Port 8000 is already in use": Gamio is already open in another window.
  - Windows SmartScreen / antivirus warns about an unknown program: the exe is not
    code-signed. Choose "More info" > "Run anyway", or ask your school IT to allow it.
