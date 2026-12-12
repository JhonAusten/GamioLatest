# Gamio (Flask + MySQL)

Teacher dashboard for Gamio, a game-based learning system for **Preschool/Kindergarten and Grades 1-6**:
classes and rosters, AI quiz generation from lesson files, game sessions, and score reports.
Built with **HTML/CSS, Python (Flask) and MySQL**. The Godot game talks to it through a small JSON API.

## Setup (Windows + XAMPP)

1. Open the **XAMPP Control Panel** and click **Start** next to **MySQL**.
2. In this folder, open a terminal and run:
   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill it in (at least `SECRET_KEY`; `GEMINI_API_KEY` for AI quizzes;
   `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` for real OTP emails).
4. Create the database and tables:
   ```
   python init_db.py
   ```
   (or import `schema.sql` using phpMyAdmin at http://localhost/phpmyadmin).
   If you created the database from an earlier version of this project, drop it first
   (phpMyAdmin: select `gamio`, then Operations, then Delete the database) and run this step again.
5. Optional demo data (teacher `demo` / password `demo1234`):
   ```
   python seed_demo.py
   ```
6. Start the server:
   ```
   python run.py
   ```
   Open http://127.0.0.1:8000

The server uses port **8000**, the same address the Godot game already uses, and only this computer can reach it.

## Project layout

| Path | What it does |
|---|---|
| `app.py`, `run.py` | Flask app setup and the start script |
| `config.py`, `.env` | Settings (database, API key, email) |
| `schema.sql`, `init_db.py` | MySQL tables and the script that creates them |
| `db.py` | Plain-SQL helpers (PyMySQL) |
| `security.py` | Login guard, CSRF tokens, hashed one-time codes |
| `routes/` | Pages (`auth`, `main`, `classes`, `reports`) and the game's JSON `api` |
| `ai_quiz.py` | Lesson file, then text, then Gemini, then validated questions |
| `templates/`, `static/` | HTML (Jinja) and CSS / images |

## API used by the game (unchanged URLs)

`GET /api/session/<code>/roster/` · `GET /api/session/<code>/questions/` ·
`POST /api/session/<code>/answer/` · `POST /api/session/<code>/finish/` (body: `student_id`, `score`, optional `completed`; `completed:false` records the attempt without a badge) · `GET /api/ping`
