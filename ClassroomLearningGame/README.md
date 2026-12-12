# Classroom Learning Game (group quiz)

    ClassroomLearningGame/
      godot_project/   Godot 4.7 game (open project.godot)
      python_camera/   OpenCV card reader, started automatically by the game

## How it fits together
- Teacher makes a quiz in the Flask dashboard and starts a session for a class -> gets a 6-character code.
- In the game, type the code on the main menu. The game downloads the roster and quiz
  (GET /api/session/<code>/roster/ and /questions/), plays the session, and sends results back
  (POST /answer/ for each answer, POST /finish/ per student with accuracy %).
- Four students answer at once: Camera 1 left/right = zones C1_L, C1_R; Camera 2 = C2_L, C2_R.
  Every group answers question 1, then every group answers question 2, and so on.
- The Python program reads the cameras and sends JSON over UDP (127.0.0.1:9999). Godot launches it
  with the "Start camera program" button and stops it when the game closes.
- Without the dashboard: "Start offline session" uses data/students.json and data/questions.json.
- Without cameras: the colored A-D buttons on the quiz screen send answers through the same path.

## First run (Windows)
1. Dashboard: start XAMPP MySQL, then `python run.py` in gamio_flask (http://127.0.0.1:8000).
2. Camera program (once):
       cd python_camera
       python -m venv .venv
       .venv\Scripts\activate
       pip install -r requirements.txt
       python camera_bridge.py --list-cameras     (note which device_index works; edit camera_config.json)
       python camera_bridge.py --preview          (see the zones and detected letters; press q to quit)
3. Game: open godot_project/project.godot in Godot, press F5.

## Answer cards
Red = A, Blue = B, Green = C, Yellow = D. Large, matte, not laminated.
The detector only looks at color; calibrate HSV ranges in python_camera/detector.py under your lighting.
A zone only accepts a new card after the old one has been lowered (card removal re-arms it).

## Tests (no cameras or dashboard needed)
    cd godot_project
    tests/run_all_tests.sh /path/to/godot
Covers: detector on synthetic cards, zone state machine, rotation/scoring/leaderboard, the real quiz screen
driven by a bot, the dashboard API against a mock server, and Godot auto-launching the Python bridge.

## Not built yet
Camera setup/calibration screen (use `--preview` and edit camera_config.json for now), teacher manual
answer override, restart round, zone reassignment, speed of Windows camera auto-detection.
