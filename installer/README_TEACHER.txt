GAMIO: QUICK START FOR TEACHERS
================================

START
  Double-click the Gamio icon on the desktop. A small window says "Starting..." and then your
  web browser opens on the Gamio dashboard. (The first start can take about a minute.)
  If you double-click it again while it is already open, it simply shows the dashboard again.

FIRST TIME
  1. Click "Create one" and sign up. If email is not set up, the 6-digit code appears on the screen.
  2. Start Menu > Gamio > "Settings (API key, email - Notepad)". Paste your Google Gemini key after
     GEMINI_API_KEY= so the AI can write quizzes from your lessons, save the file, then use
     "Quit Gamio" and start Gamio again. (This file exists once Gamio has been started one time.)

RUN A QUIZ
  1. Dashboard > Upload file: choose your lesson (PDF, DOCX or PPTX). Check the questions, then Publish.
  2. Dashboard menu (top right) > Manage Class: make a class, add the students.
  3. Open the class, choose the quiz, press Start session. You get a 6-character code.
  4. Click "Game UI" on the dashboard (or open the game). Type the code and press Join and start.
  5. Students stand in their places and raise a colored card:  Red = A,  Blue = B,  Green = C,  Yellow = D.
  Press Escape or Space in the game to pause (Resume / Skip question / End session).

NEW IN 1.1
  Import students: open a class, choose a CSV, Excel or text file, press Import.
  Out of time: press Escape, then "Save and quit". To continue, type the SAME code
  in the game. Do not press "Start session" again.
  Old sessions: press "End" beside a session under Active sessions.

CAMERA
  Plug in the webcam BEFORE starting the game, directly into the computer (not a shared hub).
  Place it so all four students and their cards are in view: the picture is split into four strips.
  The camera starts by itself when you press "Join and start" and stops when the session ends.
  Start Menu > Gamio > "Camera test" shows what the camera sees and which card it reads.
  If the wrong camera is used (for example the laptop's own), Start Menu > Gamio > "Camera settings",
  change "device_index" (0, 1, 2 ...), save, and try again.

CLOSE
  Dashboard menu (top right) > "Quit Gamio". This closes the dashboard and its database properly.
  You can also use Start Menu > Gamio > "Quit Gamio".

WHERE IS MY DATA?
  Everything you create (quizzes, students, scores, settings) is saved on this computer in
  %LOCALAPPDATA%\Gamio  (Start Menu > Gamio > "Open Gamio data and logs folder").
  Updating or reinstalling Gamio keeps it. To back it up, close Gamio and copy that folder.

PROBLEMS
  - Nothing opens / error message: open the data folder, then the "logs" folder, and send gamio.log to the developer.
  - "Port 8000 is used by another program": restart the computer and try again.
  - Windows says "unknown publisher": click More info > Run anyway (the installer is not code-signed).
