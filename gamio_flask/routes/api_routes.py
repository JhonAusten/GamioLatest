"""JSON API used by the Godot game.
URLs and JSON shapes match the old Django version, so the game client works unchanged."""
from flask import Blueprint, jsonify, request

from db import execute, query, transaction

bp = Blueprint("api", __name__)


# ---------------------------------------------------------------- helpers
def _session(code):
    return query(
        "SELECT gs.*, q.title AS quiz_title, q.seconds_per_question FROM game_sessions gs JOIN quizzes q ON q.id = gs.quiz_id "
        "WHERE gs.code=%s AND gs.is_active=1", (str(code).upper(),), one=True)


def _student_in_session(session_id, student_id):
    return query(
        "SELECT st.* FROM students st JOIN session_students ss ON ss.student_id = st.id "
        "WHERE ss.session_id=%s AND st.id=%s", (session_id, student_id), one=True)


def _error(message, status):
    return jsonify({"error": message}), status


def _json():
    return request.get_json(silent=True) or {}


@bp.route("/api/ping")
def ping():
    """Lets the game check that a server address is correct."""
    return jsonify({"ok": True, "app": "gamio"})


# -------------------------------------------------- data the game downloads
@bp.route("/api/session/<code>/questions/")
def session_questions(code):
    session_row = _session(code)
    if not session_row:
        return _error("Session not found or inactive", 404)

    rows = query(
        "SELECT q.id AS qid, q.text AS qtext, o.text AS otext, o.is_correct "
        "FROM questions q JOIN answer_options o ON o.question_id = q.id WHERE q.quiz_id=%s "
        "ORDER BY q.sort_order, q.id, o.sort_order, o.id", (session_row["quiz_id"],))
    questions, index = [], {}
    for r in rows:
        if r["qid"] not in index:
            index[r["qid"]] = {"text": r["qtext"], "options": [], "correct": 0, "_found": False}
            questions.append(index[r["qid"]])
        q = index[r["qid"]]
        if r["is_correct"] and not q["_found"]:
            q["correct"], q["_found"] = len(q["options"]), True
        q["options"].append(r["otext"])
    for q in questions:
        q.pop("_found")
    return jsonify({
        "theme": session_row["quiz_title"],
        "settings": {"answer_seconds": session_row["seconds_per_question"],
                     "questions_per_turn": session_row["questions_per_turn"]},
        "questions": questions,
    })


@bp.route("/api/session/<code>/roster/")
def session_roster(code):
    session_row = _session(code)
    if not session_row:
        return _error("Session not found or inactive", 404)
    students = query(
        "SELECT st.id, st.name, st.color_hex, st.gender, st.face_image FROM students st "
        "JOIN session_students ss ON ss.student_id = st.id WHERE ss.session_id=%s ORDER BY st.name",
        (session_row["id"],))
    return jsonify({"students": students})


# --------------------------------------------------- results the game sends
@bp.route("/api/session/<code>/answer/", methods=["POST"])
def submit_answer(code):
    session_row = _session(code)
    if not session_row:
        return _error("Session not found or inactive", 404)
    data = _json()
    try:
        student_id, was_correct = int(data["student_id"]), bool(data["was_correct"])
    except (KeyError, ValueError, TypeError):
        return _error("Invalid payload", 400)

    student = _student_in_session(session_row["id"], student_id)
    if not student:
        return _error("Student not in this session", 404)
    if was_correct:
        execute("UPDATE students SET points = points + 1 WHERE id=%s", (student_id,))
        student["points"] += 1
    return jsonify({"ok": True, "points": student["points"]})


@bp.route("/api/session/<code>/finish/", methods=["POST"])
def submit_finish(code):
    session_row = _session(code)
    if not session_row:
        return _error("Session not found or inactive", 404)
    data = _json()
    try:
        student_id = int(data["student_id"])
        score = max(0, min(100, int(data.get("score", 100))))
        completed = bool(data.get("completed", True))  # false when the class was defeated: attempt kept, no badge
    except (KeyError, ValueError, TypeError):
        return _error("Invalid payload", 400)

    student = _student_in_session(session_row["id"], student_id)
    if not student:
        return _error("Student not in this session", 404)
    with transaction() as cur:
        if completed:
            cur.execute("UPDATE students SET badges = badges + 1 WHERE id=%s", (student_id,))
        cur.execute("INSERT INTO quiz_attempts (quiz_id, student_id, score) VALUES (%s, %s, %s)",
                    (session_row["quiz_id"], student_id, score))
    return jsonify({"ok": True, "badges": student["badges"] + (1 if completed else 0)})

@bp.route("/api/session/<code>/end/", methods=["POST"])
def end_session(code):
    """Soft delete: the game is over, so hide the session but keep its record."""
    execute("UPDATE game_sessions SET is_active=0, ended_at=NOW() WHERE code=%s AND is_active=1",
            (str(code).upper(),))
    return jsonify({"ok": True})

@bp.route("/api/latest-session/")
def latest_session():
    """The game's main menu asks for the newest active session, so nobody types or pastes the code.
    Only answers on the computer that runs the dashboard."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return _error("Only available on the computer that runs the dashboard", 403)
    row = query(
        "SELECT gs.code, q.title AS quiz_title, "
        "(SELECT CONCAT(c.grade, ' - ', c.section) FROM session_students ss "
        " JOIN students st ON st.id = ss.student_id JOIN school_classes c ON c.id = st.class_id "
        " WHERE ss.session_id = gs.id LIMIT 1) AS class_name "
        "FROM game_sessions gs JOIN quizzes q ON q.id = gs.quiz_id "
        "WHERE gs.is_active=1 ORDER BY gs.created_at DESC, gs.id DESC LIMIT 1", one=True)
    if not row:
        return _error("No active session", 404)
    return jsonify(row)