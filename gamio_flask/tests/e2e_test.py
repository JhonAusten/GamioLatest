"""End-to-end checks. Run against a THROWAWAY database (set DB_NAME=gamio_test in .env), freshly created:
    python init_db.py && python seed_demo.py && python tests/e2e_test.py
"""
import io, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import routes.auth_routes as auth_routes
from app import app
from db import execute, query

results = []
def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{detail}]" if (detail and not cond) else ""))

sent = []
auth_routes.send_otp_email = lambda to, code, purpose="signup": (sent.append((to, code, purpose)) or (True, None))

def token(cl):
    with cl.session_transaction() as s: return s.get("_csrf", "")
def post(cl, url, data=None, **kw):
    data = dict(data or {}); data["csrf_token"] = token(cl); return cl.post(url, data=data, **kw)
def fresh(url="/login/"):
    cl = app.test_client(); cl.get(url); return cl

# ---------- public pages + CSRF
c = app.test_client()
for url in ("/", "/login/", "/signup/", "/forgot-password/"):
    check(f"GET {url} renders", c.get(url).status_code == 200)
check("POST without CSRF token is rejected", app.test_client().post("/login/", data={"username": "demo", "password": "x"}).status_code == 400)

# ---------- signup + OTP
c.get("/signup/")
base = {"full_name": "Test Teacher", "class_name": "Grade 2 - Joy", "username": "tteacher", "email": "t@example.com",
        "password": "password1", "confirm_password": "password1"}
check("signup rejects mismatched passwords", b"Passwords don" in post(c, "/signup/", {**base, "confirm_password": "nope"}).data)
check("signup rejects a taken username", b"already taken" in post(c, "/signup/", {**base, "username": "demo"}).data)
r = post(c, "/signup/", base, follow_redirects=True)
check("valid signup moves to the OTP step", b"Check your inbox" in r.data and sent[-1][0] == "t@example.com")
code = sent[-1][1]
check("OTP is NOT readable from the browser cookie", code.encode() not in c.get_cookie("session").value.encode())
with app.app_context():
    h = query("SELECT code_hash FROM otp_codes ORDER BY id DESC LIMIT 1", one=True)["code_hash"]
check("OTP is stored hashed in MySQL", h != code and len(h) == 64)
bad = "000000" if code != "000000" else "111111"
check("wrong OTP is rejected", b"match" in post(c, "/signup/", {"action": "verify_code", **{f"d{i}": bad[i] for i in range(6)}}, follow_redirects=True).data)
r = post(c, "/signup/", {"action": "verify_code", **{f"d{i}": code[i] for i in range(6)}}, follow_redirects=True)
check("correct OTP creates the account", b"Account created" in r.data)
with app.app_context():
    t = query("SELECT * FROM teachers WHERE username='tteacher'", one=True)
check("teacher stored with hashed password and split name", t and t["password_hash"] != "password1" and t["first_name"] == "Test")

c2 = fresh("/signup/")
post(c2, "/signup/", {**base, "username": "locktest", "email": "l@example.com"})
real = sent[-1][1]; wrong = "999999" if real != "999999" else "888888"
for _ in range(5): post(c2, "/signup/", {"action": "verify_code", **{f"d{i}": wrong[i] for i in range(6)}})
r = post(c2, "/signup/", {"action": "verify_code", **{f"d{i}": real[i] for i in range(6)}}, follow_redirects=True)
check("OTP locks after 5 wrong tries", b"Too many" in r.data)

# ---------- login
t3 = fresh()
check("login rejects a wrong password", b"Invalid user name or password" in post(t3, "/login/", {"username": "demo", "password": "WRONG"}).data)
r = post(t3, "/login/", {"username": "DEMO", "password": "demo1234"}, follow_redirects=True)
check("login works (case-insensitive username)", b"Welcome back" in r.data)
check("signed-out dashboard redirects to login", app.test_client().get("/dashboard/").status_code == 302)
o = fresh(); r = o.post("/login/?next=//evil.com", data={"username": "demo", "password": "demo1234", "csrf_token": token(o)})
check("open redirect via ?next is blocked", "evil.com" not in r.headers.get("Location", ""))
for url in ("/classes/", "/leaderboard/", "/student-scores/", "/performance/", "/quizzes/"):
    check(f"GET {url} renders", t3.get(url).status_code == 200)

# ---------- classes: the new scope (Preschool, Kindergarten, Grades 1-6 only)
r = t3.get("/classes/")
check("grade list offers Preschool, Kindergarten, Grade 1-6", all(g.encode() in r.data for g in ("Preschool", "Kindergarten", "Grade 1", "Grade 6")))
check("grade list does NOT offer Grade 7-10", not any(f"Grade {n}".encode() in r.data for n in (7, 8, 9, 10)))
for grade in ("Grade 7", "Grade 10"):
    check(f"{grade} class is rejected (out of scope)", b"choose a grade" in post(t3, "/classes/", {"grade": grade, "section": "X"}, follow_redirects=True).data)
check("create a Grade 5 class", b"Grade 5 - Wisdom" in post(t3, "/classes/", {"grade": "Grade 5", "section": "Wisdom"}, follow_redirects=True).data)
check("duplicate class is rejected", b"already have a class" in post(t3, "/classes/", {"grade": "Grade 5", "section": "Wisdom"}, follow_redirects=True).data)
check("create a Kindergarten class", b"Kindergarten - Light" in post(t3, "/classes/", {"grade": "Kindergarten", "section": "Light"}, follow_redirects=True).data)
with app.app_context():
    g5 = query("SELECT id FROM school_classes WHERE grade='Grade 5'", one=True)["id"]
    kg = query("SELECT id FROM school_classes WHERE grade='Kindergarten'", one=True)["id"]
r = t3.get(f"/classes/{g5}/")
check("class page has no input-mode selector any more", r.status_code == 200 and b'name="mode"' not in r.data and b"Individual device" not in r.data)
for i in range(14):
    post(t3, f"/classes/{g5}/", {"name": f"Student {i+1}", "gender": "Male" if i % 2 else "Female"})
with app.app_context():
    rows = query("SELECT gender, face_image FROM students WHERE class_id=%s", (g5,))
check("can add more than 12 students", len(rows) == 14, len(rows))
check("portraits match gender", all(r["face_image"].startswith("male" if r["gender"] == "Male" else "female") for r in rows))
check("portraits are varied (all 6 used before repeating)", len({r["face_image"] for r in rows}) == 6)
check("roster renders portraits", b"images/faces/" in t3.get(f"/classes/{g5}/").data)
check("missing class redirects", post(t3, "/classes/999999/", {"name": "x", "gender": "Male"}).status_code == 302)

# ---------- upload -> edit -> publish
import docx as _docx
_d = _docx.Document(); _d.add_paragraph("All about shapes. A circle is round. A square has four equal sides.")
_buf = io.BytesIO(); _d.save(_buf); docx = _buf.getvalue()
def upload(level, name="Shapes Lesson.docx", data=docx):
    return post(t3, "/dashboard/upload/", {"level_group": level, "source_file": (io.BytesIO(data), name)},
                content_type="multipart/form-data", follow_redirects=True)
r = t3.get("/dashboard/")
check("upload form offers only Preschool and Elementary", b'value="Elementary"' in r.data and b'value="Preschool"' in r.data and b"Junior High" not in r.data)
check("upload with level 'Junior High School' is rejected", b"which level" in upload("Junior High School").data)
check("non-PDF/DOCX/PPTX upload is rejected", b"PDF, DOCX, or PPTX" in upload("Elementary", "evil.exe", b"x").data)
# success path: pretend Gemini worked -> plain success message, no warning
import ai_quiz as _ai
_real = _ai.generate_with_status
_ai.generate_with_status = lambda t, l, n=15: ([{"text": "Q?", "options": ["a", "b", "c", "d"], "correct": 2}], "")
_ok = upload("Elementary", "Patched Lesson.docx").data
_ai.generate_with_status = _real
check("AI success: success message and no warning", b"Quiz generated from your file" in _ok and b"could not make questions" not in _ok)
with app.app_context():
    execute("DELETE FROM quizzes WHERE title='Patched Lesson'")
# failure path (no Gemini key in the test environment): quiz is still created, but the teacher is WARNED
_r = upload("Elementary").data
check("no AI key: draft quiz created AND teacher is warned that sample questions were used",
      b"could not make questions" in _r and b"no Gemini API key" in _r and b"Sample questions were added" in _r and b"Quiz generated from your file" not in _r)
with app.app_context():
    quiz = query("SELECT * FROM quizzes WHERE title='Shapes Lesson'", one=True)
    qid = quiz["id"]
    nq = query("SELECT COUNT(*) AS n FROM questions WHERE quiz_id=%s", (qid,), one=True)["n"]
check("quiz saved at Elementary level with 4 questions", quiz["level_group"] == "Elementary" and nq == 4, nq)
with app.app_context():
    q1 = query("SELECT id FROM questions WHERE quiz_id=%s ORDER BY sort_order LIMIT 1", (qid,), one=True)["id"]
    opts = query("SELECT id FROM answer_options WHERE question_id=%s ORDER BY sort_order", (q1,))
post(t3, f"/quizzes/{qid}/edit/", {"action": "save", f"q_text_{q1}": "EDITED question?", f"q_correct_{q1}": str(opts[2]["id"]),
                                  f"opt_text_{opts[2]['id']}": "EDITED option"})
with app.app_context():
    edited = query("SELECT text FROM questions WHERE id=%s", (q1,), one=True)["text"]
    correct = query("SELECT id FROM answer_options WHERE question_id=%s AND is_correct=1", (q1,))
check("saving edits updates text and the correct answer", edited == "EDITED question?" and len(correct) == 1 and correct[0]["id"] == opts[2]["id"])
check("add question", b"New question" in post(t3, f"/quizzes/{qid}/questions/add/", {}, follow_redirects=True).data)
with app.app_context(): newq = query("SELECT id FROM questions WHERE quiz_id=%s ORDER BY id DESC LIMIT 1", (qid,), one=True)["id"]
post(t3, f"/quizzes/{qid}/questions/{newq}/delete/", {})
with app.app_context(): check("delete question", query("SELECT id FROM questions WHERE id=%s", (newq,), one=True) is None)
check("publish shows the quiz on the Quizzes page", b"Shapes Lesson" in post(t3, f"/quizzes/{qid}/publish/", {}, follow_redirects=True).data)
upload("Preschool", "Empty One.docx")
with app.app_context():
    empty = query("SELECT id FROM quizzes WHERE title='Empty One'", one=True)["id"]; execute("DELETE FROM questions WHERE quiz_id=%s", (empty,))
check("cannot publish a quiz with no questions", b"at least one question" in post(t3, f"/quizzes/{empty}/publish/", {}, follow_redirects=True).data)
post(t3, f"/dashboard/quizzes/{empty}/discard/", {})
with app.app_context(): check("discard deletes the draft", query("SELECT id FROM quizzes WHERE id=%s", (empty,), one=True) is None)

# ---------- sessions
check("Grade 5 class lists the Elementary quiz", b"Shapes Lesson" in t3.get(f"/classes/{g5}/").data)
check("Kindergarten class does NOT list it (level mismatch)", b"Shapes Lesson" not in t3.get(f"/classes/{kg}/").data)
post(t3, f"/classes/{kg}/students/", {})  # no such route; ignored
post(t3, f"/classes/{kg}/", {"name": "Kinder One", "gender": "Female"})
check("Elementary quiz can't start in a Kindergarten class", b"matches this class" in post(t3, f"/classes/{kg}/start-session/", {"quiz": qid}, follow_redirects=True).data)
check("start a session", b"Session started" in post(t3, f"/classes/{g5}/start-session/", {"quiz": qid}, follow_redirects=True).data)
with app.app_context():
    sess = query("SELECT * FROM game_sessions ORDER BY id DESC LIMIT 1", one=True)
    members = query("SELECT COUNT(*) AS n FROM session_students WHERE session_id=%s", (sess["id"],), one=True)["n"]
check("session has a 6-character code and all 14 students", len(sess["code"]) == 6 and members == 14, members)
check("sessions table no longer has mode/device columns", not {"mode", "current_turn_student_id", "pending_answer_index"} & set(sess))
code = sess["code"]

# ---------- API used by the Godot game (no CSRF/login)
api = app.test_client()
check("API ping", api.get("/api/ping").get_json() == {"ok": True, "app": "gamio"})
r = api.get(f"/api/session/{code}/roster/"); j = r.get_json()
check("roster API: 14 students, no 'mode' key", len(j["students"]) == 14 and "mode" not in j and {"id", "name", "color_hex", "gender"} <= set(j["students"][0]), j.keys())
sid = j["students"][0]["id"]; sid2 = j["students"][1]["id"]; sid3 = j["students"][2]["id"]
j = api.get(f"/api/session/{code}/questions/").get_json()
check("questions API shape", j["theme"] == "Shapes Lesson" and len(j["questions"]) == 4 and all(set(q) == {"text", "options", "correct"} for q in j["questions"]))
check("questions API: edited text and correct index", j["questions"][0]["correct"] == 2 and j["questions"][0]["text"] == "EDITED question?")
check("unknown session code gives 404 JSON", api.get("/api/session/ZZZZZZ/roster/").status_code == 404)
check("answer API awards a point", api.post(f"/api/session/{code}/answer/", json={"student_id": sid, "was_correct": True}).get_json()["points"] == 1)
check("wrong answer awards nothing", api.post(f"/api/session/{code}/answer/", json={"student_id": sid, "was_correct": False}).get_json()["points"] == 1)
check("answer for a non-member gives 404", api.post(f"/api/session/{code}/answer/", json={"student_id": 99999999, "was_correct": True}).status_code == 404)
check("bad payload gives 400", api.post(f"/api/session/{code}/answer/", data="not json", content_type="application/json").status_code == 400)
check("finish API awards a badge", api.post(f"/api/session/{code}/finish/", json={"student_id": sid, "score": 85}).get_json()["badges"] == 1)
api.post(f"/api/session/{code}/finish/", json={"student_id": sid2, "score": 500})
with app.app_context(): sc = query("SELECT score FROM quiz_attempts WHERE student_id=%s", (sid2,), one=True)["score"]
check("finish clamps score to 0-100", sc == 100, sc)
r = api.post(f"/api/session/{code}/finish/", json={"student_id": sid3, "score": 40, "completed": False}).get_json()
with app.app_context():
    n_att = query("SELECT COUNT(*) AS n FROM quiz_attempts WHERE student_id=%s", (sid3,), one=True)["n"]
    n_bad = query("SELECT badges FROM students WHERE id=%s", (sid3,), one=True)["badges"]
check("finish with completed=false keeps the attempt but awards no badge", r["badges"] == 0 and n_att == 1 and n_bad == 0, (r, n_att, n_bad))
for path in (f"/api/session/{code}/poll-answer/", f"/api/session/{code}/device-state/{sid}/", f"/play/{code}/{sid}/"):
    check(f"removed own-device route {path.split('/')[1]}/... is gone (404)", api.get(path).status_code == 404)

# ---------- reports
check("leaderboard lists the class", b"Student 1" in t3.get(f"/leaderboard/?class={g5}").data)
r = t3.get(f"/student-scores/?class={g5}"); check("scores page shows latest score", b"Needs Support" in r.data or b"Great" in r.data)
check("performance page renders bars", b"perf-bar-fill" in t3.get(f"/performance/?class={g5}").data)
check("quizzes page renders", t3.get("/quizzes/").status_code == 200)

# ---------- quiz management: Edit (name + category), Delete, drafts visible
import time as _time, stat as _stat
from pathlib import Path as _P
from db import transaction as _tx

def _make_quiz(teacher_id, title, level="Elementary", published=1, source=None, questions=2):
    with _tx() as cur:
        cur.execute("INSERT INTO quizzes (teacher_id, title, subject, level_group, source_filename, source_file, is_published) "
                    "VALUES (%s, %s, 'New', %s, %s, %s, %s)", (teacher_id, title, level, source or "", source, published))
        quiz_id = cur.lastrowid
        for i in range(questions):
            cur.execute("INSERT INTO questions (quiz_id, text, sort_order) VALUES (%s, %s, %s)", (quiz_id, f"Q{i}?", i))
            question_id = cur.lastrowid
            for j in range(4):
                cur.execute("INSERT INTO answer_options (question_id, text, is_correct, sort_order) VALUES (%s, %s, %s, %s)",
                            (question_id, f"opt{j}", int(j == 0), j))
    return quiz_id

with app.app_context():
    demo_id = query("SELECT teacher_id AS t FROM quizzes WHERE id=%s", (qid,), one=True)["t"]
    other_id = query("SELECT id FROM teachers WHERE id != %s LIMIT 1", (demo_id,), one=True)["id"]
    draft_id = _make_quiz(demo_id, "Leftover draft", published=0)

r = t3.get("/quizzes/")
check("quizzes page has Edit and Delete buttons", b"q-btn-delete" in r.data and b"q-btn-edit" in r.data)
check("quiz rows show question count and date", b"question" in r.data and b" added " in r.data)
check("unpublished DRAFT quizzes are listed with a Draft tag", b"Leftover draft" in r.data and b"quiz-draft-tag" in r.data)
check("delete button asks for confirmation", b"This cannot be undone" in r.data)

# edit: rename + move category
r = post(t3, f"/quizzes/{draft_id}/edit/", {"action": "save", "quiz_title": "Renamed draft", "level_group": "Preschool"}, follow_redirects=True)
with app.app_context():
    row = query("SELECT title, level_group FROM quizzes WHERE id=%s", (draft_id,), one=True)
check("edit page changes the category (Elementary -> Preschool) and the name", row["level_group"] == "Preschool" and row["title"] == "Renamed draft", str(row))
check("move is confirmed to the teacher", b"Moved to Preschool quizzes" in r.data)
check("edit page shows the category selector", b'name="level_group"' in r.data and b'name="quiz_title"' in r.data)
post(t3, f"/quizzes/{draft_id}/edit/", {"action": "save", "quiz_title": "Renamed draft", "level_group": "Grade 9"})
with app.app_context():
    check("invalid category is ignored", query("SELECT level_group FROM quizzes WHERE id=%s", (draft_id,), one=True)["level_group"] == "Preschool")
r = post(t3, f"/quizzes/{draft_id}/edit/", {"action": "save", "quiz_title": "   ", "level_group": "Preschool"}, follow_redirects=True)
with app.app_context():
    check("empty name is rejected, old name kept", b"name can" in r.data and query("SELECT title FROM quizzes WHERE id=%s", (draft_id,), one=True)["title"] == "Renamed draft")
post(t3, f"/quizzes/{draft_id}/edit/", {"action": "save", "quiz_title": "Renamed draft", "level_group": "Elementary"})
with app.app_context():
    check("and back to Elementary", query("SELECT level_group FROM quizzes WHERE id=%s", (draft_id,), one=True)["level_group"] == "Elementary")
    # a moved quiz follows the class-level rule
    post(t3, f"/quizzes/{draft_id}/edit/", {"action": "publish", "quiz_title": "Renamed draft", "level_group": "Preschool"})
    check("Publish saves the new category too", query("SELECT is_published, level_group FROM quizzes WHERE id=%s", (draft_id,), one=True) == {"is_published": 1, "level_group": "Preschool"})

# delete: cascades, keeps students, removes the lesson file, is limited to the owner
upload_dir = _P(app.config["UPLOAD_FOLDER"]); upload_dir.mkdir(exist_ok=True)
lesson = upload_dir / "e2e_delete_me.docx"; lesson.write_bytes(b"x")
with app.app_context():
    dup_id = _make_quiz(demo_id, "Duplicate to delete", source="e2e_delete_me.docx")
    stu = query("SELECT id FROM students WHERE teacher_id=%s LIMIT 1", (demo_id,), one=True)["id"]
    execute("INSERT INTO quiz_attempts (quiz_id, student_id, score) VALUES (%s, %s, 50)", (dup_id, stu))
    sess_id = execute("INSERT INTO game_sessions (teacher_id, quiz_id, code) VALUES (%s, %s, 'DEL123')", (demo_id, dup_id))
    foreign_id = _make_quiz(other_id, "Somebody else's quiz")
r = t3.get("/quizzes/")
check("confirm text mentions questions, scores and the active session",
      b"2 question(s)" in r.data and b"1 recorded student score(s)" in r.data and b"active game session(s)" in r.data)
r = post(t3, f"/quizzes/{dup_id}/delete/", {}, follow_redirects=True)
with app.app_context():
    gone = query("SELECT id FROM quizzes WHERE id=%s", (dup_id,), one=True) is None
    no_q = query("SELECT COUNT(*) AS n FROM questions WHERE quiz_id=%s", (dup_id,), one=True)["n"] == 0
    no_a = query("SELECT COUNT(*) AS n FROM quiz_attempts WHERE quiz_id=%s", (dup_id,), one=True)["n"] == 0
    no_s = query("SELECT COUNT(*) AS n FROM game_sessions WHERE id=%s", (sess_id,), one=True)["n"] == 0
    stu_ok = query("SELECT id FROM students WHERE id=%s", (stu,), one=True) is not None
check("delete removes the quiz and everything under it", gone and no_q and no_a and no_s)
check("delete keeps the student", stu_ok)
check("delete confirms to the teacher", b"was deleted" in r.data)
check("delete removes the uploaded lesson file", not lesson.exists())
check("API for a deleted quiz's session is a clean 404", app.test_client().get("/api/session/DEL123/questions/").status_code == 404)
post(t3, f"/quizzes/{foreign_id}/delete/", {})
with app.app_context():
    check("a teacher cannot delete another teacher's quiz", query("SELECT id FROM quizzes WHERE id=%s", (foreign_id,), one=True) is not None)
    execute("DELETE FROM quizzes WHERE id=%s", (foreign_id,))
check("delete needs a CSRF token", t3.post(f"/quizzes/{draft_id}/delete/").status_code == 400)
check("delete needs a login", post(fresh(), f"/quizzes/{draft_id}/delete/", {}).status_code == 302)
post(t3, f"/quizzes/{draft_id}/delete/", {})
with app.app_context():
    check("a published quiz can be deleted too", query("SELECT id FROM quizzes WHERE id=%s", (draft_id,), one=True) is None)

# ---------- "Game UI" button launches the game
import routes.game_routes as gr, tempfile
dash = t3.get("/dashboard/").data
check("Game UI is a button that posts to /launch-game/ (no longer a link to the quizzes page)",
      b'action="/launch-game/"' in dash and b"Game UI" in dash and b'href="/quizzes/"' not in dash.split(b"Game UI")[0][-400:])
tmp = _P(tempfile.mkdtemp())
(tmp / "Game").mkdir(); (tmp / "Game" / "Game.exe").write_text("x")
(tmp / "godot").write_text("x"); (tmp / "proj").mkdir(); (tmp / "proj" / "project.godot").write_text("x")
cmd, cwd, err = gr.resolve_game_command({}, tmp)
check("auto-detects Game/Game.exe next to the dashboard", err == "" and cmd == [str((tmp / "Game" / "Game.exe").resolve())], str((cmd, err)))
_empty = _P(tempfile.mkdtemp()) / "app"; _empty.mkdir()
check("nothing configured -> clear setup message", gr.resolve_game_command({}, _empty)[2] == gr.NOT_SET_UP)
check("GAME_EXE_PATH wins and must exist", gr.resolve_game_command({"GAME_EXE_PATH": str(tmp / "nope.exe")}, tmp)[2].startswith("GAME_EXE_PATH points to a file")
      and gr.resolve_game_command({"GAME_EXE_PATH": str(tmp / "godot")}, tmp)[0] == [str(tmp / "godot")])
check("Godot + project folder -> 'godot --path <project>'",
      gr.resolve_game_command({"GODOT_EXE_PATH": str(tmp / "godot"), "GAME_PROJECT_PATH": str(tmp / "proj")}, tmp)[0] == [str(tmp / "godot"), "--path", str(tmp / "proj")])
check("Godot path without project.godot is rejected",
      "project.godot" in gr.resolve_game_command({"GODOT_EXE_PATH": str(tmp / "godot"), "GAME_PROJECT_PATH": str(tmp)}, tmp)[2])

app.config["GAME_EXE_PATH"] = ""; app.config["GODOT_EXE_PATH"] = ""; app.config["GAME_PROJECT_PATH"] = ""
gr._game_process = None
r = post(t3, "/launch-game/", {}, follow_redirects=True)
check("button without setup shows how to set it up (no crash)", b"not set up yet" in r.data and r.status_code == 200)
check("launch needs a CSRF token", t3.post("/launch-game/").status_code == 400)
check("launch needs a login", post(fresh(), "/launch-game/", {}).status_code == 302)
r = post(t3, "/launch-game/", {}, environ_overrides={"REMOTE_ADDR": "203.0.113.5"}, follow_redirects=True)
check("launch from another computer is refused", b"only be started from the computer" in r.data)

marker = tmp / "started.txt"
fake = tmp / "fake_game.sh"
fake.write_text(f"#!/bin/sh\necho started > '{marker}'\nsleep 4\n"); fake.chmod(fake.stat().st_mode | _stat.S_IEXEC)
app.config["GAME_EXE_PATH"] = str(fake)
r = post(t3, "/launch-game/", {}, follow_redirects=True)
check("launch starts the game program", b"Starting the game" in r.data)
for _ in range(40):
    if marker.exists(): break
    _time.sleep(0.1)
check("the game program really ran", marker.exists())
r = post(t3, "/launch-game/", {}, follow_redirects=True)
check("a second click does not open a second copy", b"already running" in r.data)
gr._game_process.kill(); gr._game_process.wait()
app.config["GAME_EXE_PATH"] = str(tmp / "missing.exe")
check("missing game file gives a clear error", b"does not exist" in post(t3, "/launch-game/", {}, follow_redirects=True).data)
app.config["GAME_EXE_PATH"] = ""

# ---------- forgot password
fp = fresh("/forgot-password/")
check("reset step 1 -> 2", b"Check your inbox" in post(fp, "/forgot-password/", {"action": "send_code", "email": "t@example.com"}, follow_redirects=True).data)
rc = [s for s in sent if s[2] == "reset"][-1][1]
check("reset code accepted", b"Set a new password" in post(fp, "/forgot-password/", {"action": "verify_code", **{f"d{i}": rc[i] for i in range(6)}}, follow_redirects=True).data)
check("password changed", b"Password changed" in post(fp, "/forgot-password/", {"action": "change_password", "password1": "newpass123", "password2": "newpass123"}, follow_redirects=True).data)
post(fp, "/forgot-password/", {"action": "restart"})
check("can sign in with the NEW password", b"Welcome back" in post(fresh(), "/login/", {"username": "tteacher", "password": "newpass123"}, follow_redirects=True).data)
n0 = len(sent); gh = fresh("/forgot-password/")
check("unknown account: generic message and NO email sent", b"If an account matches" in post(gh, "/forgot-password/", {"action": "send_code", "email": "ghost@nowhere.com"}, follow_redirects=True).data and len(sent) == n0)

post(t3, f"/classes/{g5}/remove/", {})
with app.app_context(): check("deleting a class cascades to its students", query("SELECT COUNT(*) AS n FROM students WHERE class_id=%s", (g5,), one=True)["n"] == 0)

failed = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
for n in failed: print("  FAILED:", n)
