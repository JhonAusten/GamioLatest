import csv
import io
import uuid
from datetime import datetime
from pathlib import Path

from flask import (Blueprint, Response, current_app, flash, g, redirect, render_template,
                   request, session, url_for)
from openpyxl import Workbook
from openpyxl.styles import Font

import ai_quiz
from constants import LEVEL_GROUPS, NUM_QUESTION_CHOICES, PASSING_SCORE, SECONDS_CHOICES
from db import execute, query, transaction
from security import login_required
from utils import date_filter, round_avg

bp = Blueprint("main", __name__)


def _own_quiz(quiz_id):
    return query("SELECT * FROM quizzes WHERE id=%s AND teacher_id=%s", (quiz_id, g.teacher["id"]), one=True)


# ================================================================ dashboard
@bp.route("/dashboard/")
@login_required
def dashboard():
    tid = g.teacher["id"]
    students = query(
        "SELECT s.id, s.name, s.color_hex, s.points, s.badges, "
        "(SELECT AVG(a.score) FROM quiz_attempts a WHERE a.student_id = s.id) AS avg_score "
        "FROM students s WHERE s.teacher_id=%s", (tid,))
    for s in students:
        s["average_score"] = round_avg(s["avg_score"])

    published = query("SELECT COUNT(*) AS n FROM quizzes WHERE teacher_id=%s AND is_published=1",
                      (tid,), one=True)["n"]

    ready_quiz = None
    ready_id = session.get("ready_quiz_id")
    if ready_id:
        ready_quiz = query("SELECT * FROM quizzes WHERE id=%s AND teacher_id=%s AND is_published=0",
                           (ready_id, tid), one=True)
        if not ready_quiz:
            session.pop("ready_quiz_id", None)

    rated = [s for s in students if s["average_score"] is not None]
    return render_template(
        "dashboard.html",
        stat_total_students=len(students),
        stat_published=published,
        today=datetime.now(),

        stat_needs_attention=sum(1 for s in rated if s["average_score"] < PASSING_SCORE),
        ready_quiz=ready_quiz,
        level_groups=LEVEL_GROUPS,
        top_students=sorted(students, key=lambda s: -s["points"])[:5],
        great_students=[s for s in rated if s["average_score"] >= PASSING_SCORE][:3],
        support_students=[s for s in rated if s["average_score"] < PASSING_SCORE][:3],
    )


# ============================================================ quiz upload
@bp.route("/dashboard/upload/", methods=["POST"])
@login_required
def upload_quiz():
    file = request.files.get("source_file")
    level_group = request.form.get("level_group", "")

    if not file or not file.filename:
        flash("Please choose a file to upload.", "error")
        return redirect(url_for("main.dashboard"))
    original = Path(file.filename).name
    ext = Path(original).suffix.lower()
    if ext not in current_app.config["ALLOWED_UPLOADS"]:
        flash("Please upload a PDF, DOCX, or PPTX file.", "error")
        return redirect(url_for("main.dashboard"))
    if level_group not in LEVEL_GROUPS:
        flash("Please choose which level this quiz is for.", "error")
        return redirect(url_for("main.dashboard"))
    num_questions = request.form.get("num_questions", 15, type=int)
    seconds = request.form.get("seconds", 15, type=int)
    if num_questions not in NUM_QUESTION_CHOICES or seconds not in SECONDS_CHOICES:
        flash("Please choose the number of questions and the time per question from the lists.", "error")
        return redirect(url_for("main.dashboard"))

    data = file.read()
    if not data:
        flash("That file is empty.", "error")
        return redirect(url_for("main.dashboard"))

    stored_name = f"{uuid.uuid4().hex}{ext}"
    (Path(current_app.config["UPLOAD_FOLDER"]) / stored_name).write_bytes(data)

    title = (Path(original).stem.replace("-", " ").replace("_", " ").strip() or "New Quiz")[:150]
    questions, problem = ai_quiz.generate_with_status(
        ai_quiz.extract_text(original, data), level_group, num_questions)

    with transaction() as cur:
        cur.execute(
            "INSERT INTO quizzes (teacher_id, title, subject, level_group, source_filename, source_file, "
            "seconds_per_question) VALUES (%s, %s, 'New', %s, %s, %s, %s)",
            (g.teacher["id"], title, level_group, original[:255], stored_name, seconds))
        quiz_id = cur.lastrowid
        for i, q in enumerate(questions):
            cur.execute("INSERT INTO questions (quiz_id, text, sort_order) VALUES (%s, %s, %s)",
                        (quiz_id, str(q["text"]), i))
            question_id = cur.lastrowid
            for j, option in enumerate(q["options"]):
                cur.execute(
                    "INSERT INTO answer_options (question_id, text, is_correct, sort_order) VALUES (%s, %s, %s, %s)",
                    (question_id, str(option)[:255], int(j == q["correct"]), j))

    session["ready_quiz_id"] = quiz_id
    if problem:
        flash(f"The AI could not make questions from this file ({problem}). "
              "Sample questions were added instead. Fix the problem, then use \"Discard & re-upload\".", "error")
        return redirect(url_for("main.dashboard"))
    # success: go straight to the new quiz so the teacher can review it
    return redirect(url_for("main.edit_questions", quiz_id=quiz_id, new=1))


@bp.route("/dashboard/quizzes/<int:quiz_id>/discard/", methods=["POST"])
@login_required
def discard_quiz(quiz_id):
    quiz = query("SELECT id FROM quizzes WHERE id=%s AND teacher_id=%s AND is_published=0",
                 (quiz_id, g.teacher["id"]), one=True)
    if not quiz:
        flash("That draft no longer exists.", "error")
        return redirect(url_for("main.dashboard"))
    execute("DELETE FROM quizzes WHERE id=%s", (quiz_id,))  # questions and options cascade
    if session.get("ready_quiz_id") == quiz_id:
        session.pop("ready_quiz_id", None)
    flash("Quiz discarded. Upload a new file to try again.", "info")
    return redirect(url_for("main.dashboard"))


# ================================================== review / edit / publish
def _questions_with_options(quiz_id):
    questions = query("SELECT id, text FROM questions WHERE quiz_id=%s ORDER BY sort_order, id", (quiz_id,))
    options = query(
        "SELECT o.id, o.question_id, o.text, o.is_correct FROM answer_options o "
        "JOIN questions q ON q.id = o.question_id WHERE q.quiz_id=%s ORDER BY o.sort_order, o.id", (quiz_id,))
    by_question = {q["id"]: [] for q in questions}
    for o in options:
        by_question[o["question_id"]].append(o)
    for q in questions:
        q["options"] = by_question[q["id"]]
    return questions


def _publish_problem(quiz_id):
    """A quiz must have questions, and every question needs exactly one marked answer."""
    questions = _questions_with_options(quiz_id)
    if not questions:
        return "Add at least one question before publishing."
    for n, q in enumerate(questions, start=1):
        if not any(o["is_correct"] for o in q["options"]):
            return f"Question {n} has no correct answer selected."
    return None


def _publish(quiz):
    problem = _publish_problem(quiz["id"])
    if problem:
        flash(problem, "error")
        return False
    execute("UPDATE quizzes SET is_published=1 WHERE id=%s", (quiz["id"],))
    if session.get("ready_quiz_id") == quiz["id"]:
        session.pop("ready_quiz_id", None)
    accordion = session.get("quiz_accordion", {})
    accordion[quiz["level_group"]] = True
    session["quiz_accordion"] = accordion
    flash(f"Quiz added to {quiz['level_group']} quizzes.", "success")
    return True


def _save_quiz_settings(quiz):
    """Quiz name and category (Preschool / Elementary) from the edit form."""
    title = request.form.get("quiz_title", "").strip()
    level = request.form.get("level_group", "")
    if request.form.get("quiz_title") is not None and not title:
        flash("The quiz name can't be empty.", "error")
    elif title and len(title) > 150:
        flash("The quiz name is too long (150 characters at most).", "error")
    elif title and title != quiz["title"]:
        execute("UPDATE quizzes SET title=%s WHERE id=%s", (title, quiz["id"]))
    if level in LEVEL_GROUPS and level != quiz["level_group"]:
        execute("UPDATE quizzes SET level_group=%s WHERE id=%s", (level, quiz["id"]))
        accordion = session.get("quiz_accordion", {})
        accordion[level] = True
        session["quiz_accordion"] = accordion
        flash(f"Moved to {level} quizzes.", "success")
    seconds = request.form.get("seconds_per_question", type=int)
    if seconds in SECONDS_CHOICES and seconds != quiz["seconds_per_question"]:
        execute("UPDATE quizzes SET seconds_per_question=%s WHERE id=%s", (seconds, quiz["id"]))


def _save_edits(quiz_id):
    questions = _questions_with_options(quiz_id)
    with transaction() as cur:
        for q in questions:
            text = request.form.get(f"q_text_{q['id']}")
            if text is not None and text.strip():
                cur.execute("UPDATE questions SET text=%s WHERE id=%s", (text.strip(), q["id"]))
            correct_id = request.form.get(f"q_correct_{q['id']}")
            for o in q["options"]:
                opt_text = request.form.get(f"opt_text_{o['id']}")
                if opt_text is not None:
                    cur.execute("UPDATE answer_options SET text=%s WHERE id=%s", (opt_text.strip()[:255], o["id"]))
                if correct_id is not None:
                    cur.execute("UPDATE answer_options SET is_correct=%s WHERE id=%s",
                                (int(str(o["id"]) == correct_id), o["id"]))


@bp.route("/quizzes/<int:quiz_id>/edit/", methods=["GET", "POST"])
@login_required
def edit_questions(quiz_id):
    quiz = _own_quiz(quiz_id)
    if not quiz:
        flash("Quiz not found.", "error")
        return redirect(url_for("main.scoreboard"))

    if request.method == "POST":
        action = request.form.get("action")
        if action in ("save", "publish"):
            _save_quiz_settings(quiz)
            quiz = _own_quiz(quiz_id)   # re-read: the name or category may have changed
        if action == "save":
            _save_edits(quiz_id)
            flash("Draft saved.", "success")
            return redirect(url_for("main.edit_questions", quiz_id=quiz_id))
        if action == "publish":
            _save_edits(quiz_id)
            if _publish(quiz):
                return redirect(url_for("main.scoreboard"))
            return redirect(url_for("main.edit_questions", quiz_id=quiz_id))

    questions = _questions_with_options(quiz_id)
    return render_template("edit_questions.html", quiz=quiz, questions=questions, question_count=len(questions),
                           level_groups=LEVEL_GROUPS, seconds_choices=SECONDS_CHOICES)


@bp.route("/quizzes/<int:quiz_id>/publish/", methods=["POST"])
@login_required
def publish_quiz(quiz_id):
    quiz = _own_quiz(quiz_id)
    if not quiz:
        flash("Quiz not found.", "error")
        return redirect(url_for("main.dashboard"))
    if _publish(quiz):
        return redirect(url_for("main.scoreboard"))
    return redirect(url_for("main.edit_questions", quiz_id=quiz_id))


@bp.route("/quizzes/<int:quiz_id>/questions/add/", methods=["POST"])
@login_required
def add_question(quiz_id):
    quiz = _own_quiz(quiz_id)
    if not quiz:
        return redirect(url_for("main.scoreboard"))
    count = query("SELECT COUNT(*) AS n FROM questions WHERE quiz_id=%s", (quiz_id,), one=True)["n"]
    with transaction() as cur:
        cur.execute("INSERT INTO questions (quiz_id, text, sort_order) VALUES (%s, %s, %s)",
                    (quiz_id, "New question \u2014 type here", count))
        question_id = cur.lastrowid
        for j, label in enumerate(["Option A", "Option B", "Option C", "Option D"]):
            cur.execute("INSERT INTO answer_options (question_id, text, is_correct, sort_order) VALUES (%s, %s, %s, %s)",
                        (question_id, label, int(j == 0), j))
    return redirect(url_for("main.edit_questions", quiz_id=quiz_id))


@bp.route("/quizzes/<int:quiz_id>/questions/<int:question_id>/delete/", methods=["POST"])
@login_required
def delete_question(quiz_id, question_id):
    if _own_quiz(quiz_id):
        execute("DELETE FROM questions WHERE id=%s AND quiz_id=%s", (question_id, quiz_id))
    return redirect(url_for("main.edit_questions", quiz_id=quiz_id))


# ================================================================ quizzes
@bp.route("/quizzes/", methods=["GET", "POST"])
@login_required
def scoreboard():
    accordion = session.get("quiz_accordion", {"Preschool": True})

    if request.method == "POST" and request.form.get("action") == "toggle":
        level = request.form.get("level")
        if level in LEVEL_GROUPS:
            accordion[level] = not accordion.get(level, False)
            session["quiz_accordion"] = accordion
        return redirect(url_for("main.scoreboard", **request.args.to_dict()))

    date_sql, date_args, date_from, date_to = date_filter("a.played_at")
    search = request.args.get("search", "").strip()
    search_sql = " AND q.title LIKE %s" if search else ""
    search_args = [f"%{search}%"] if search else []

    sections = []
    for level in LEVEL_GROUPS:
        # drafts are listed too (marked "Draft") so leftovers can be found and deleted
        rows = query(
            "SELECT q.id, q.title, q.subject, q.is_published, q.created_at, COUNT(a.id) AS total_attempts, "
            "AVG(a.score) AS avg_score, COALESCE(SUM(a.score < %s), 0) AS wrong_count, "
            "(SELECT COUNT(*) FROM questions qs WHERE qs.quiz_id = q.id) AS question_count, "
            "(SELECT COUNT(*) FROM game_sessions gs WHERE gs.quiz_id = q.id AND gs.is_active = 1) AS active_sessions "
            "FROM quizzes q LEFT JOIN quiz_attempts a ON a.quiz_id = q.id" + date_sql + " "
            "WHERE q.teacher_id=%s AND q.level_group=%s" + search_sql + " "
            "GROUP BY q.id, q.title, q.subject, q.is_published, q.created_at ORDER BY q.created_at DESC, q.id DESC",
            (PASSING_SCORE, *date_args, g.teacher["id"], level, *search_args))
        for r in rows:
            r["average_score"] = round_avg(r["avg_score"])
            r["wrong_count"] = int(r["wrong_count"])
        sections.append({"level": level, "rows": rows, "count": len(rows), "is_open": accordion.get(level, False)})
    return render_template("scoreboard.html", sections=sections, date_from=date_from, date_to=date_to, search=search)


@bp.route("/quizzes/<int:quiz_id>/delete/", methods=["POST"])
@login_required
def delete_quiz(quiz_id):
    quiz = _own_quiz(quiz_id)
    if not quiz:
        flash("Quiz not found.", "error")
        return redirect(url_for("main.scoreboard"))
    # questions, options, recorded attempts and game sessions of this quiz are removed with it (ON DELETE CASCADE)
    execute("DELETE FROM quizzes WHERE id=%s", (quiz_id,))
    if quiz.get("source_file"):
        try:
            (Path(current_app.config["UPLOAD_FOLDER"]) / Path(quiz["source_file"]).name).unlink(missing_ok=True)
        except OSError:
            pass   # the quiz is gone; a leftover lesson file is harmless
    if session.get("ready_quiz_id") == quiz_id:
        session.pop("ready_quiz_id", None)
    flash(f"\"{quiz['title']}\" was deleted.", "info")
    return redirect(url_for("main.scoreboard"))
# ================================================================ export
def _results_csv(quiz_id=None, filename="gamio-results"):
    date_sql, date_args, _, _ = date_filter("a.played_at")
    sql = ("SELECT q.title AS quiz, q.level_group, COALESCE(CONCAT(c.grade, ' - ', c.section), '') AS class_name, "
           "s.name AS student, a.score, a.played_at "
           "FROM quiz_attempts a JOIN quizzes q ON q.id = a.quiz_id JOIN students s ON s.id = a.student_id "
           "LEFT JOIN school_classes c ON c.id = s.class_id WHERE q.teacher_id=%s")
    args = [g.teacher["id"]]
    if quiz_id:
        sql += " AND q.id=%s"
        args.append(quiz_id)
    sql += date_sql + " ORDER BY q.title, a.played_at DESC, s.name"
    rows = query(sql, args + date_args)

    wb = Workbook()
    ws = wb.active
    ws.title = "Results"
    ws.append(["Quiz", "Level", "Class", "Student", "Score (%)", "Result", "Date played"])
    for r in rows:
        ws.append([r["quiz"], r["level_group"], r["class_name"], r["student"], r["score"],
                   "Great" if r["score"] >= PASSING_SCORE else "Needs Support",
                   r["played_at"]])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for col, width in zip("ABCDEFG", (30, 14, 20, 25, 11, 15, 18)):
        ws.column_dimensions[col].width = width
    for cell in ws["G"][1:]:
        cell.number_format = "yyyy-mm-dd hh:mm"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    buf = io.BytesIO()
    wb.save(buf)
    stamp = datetime.now().strftime("%Y-%m-%d")
    return Response(buf.getvalue(),
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{filename}-{stamp}.xlsx"'})


@bp.route("/quizzes/export/")
@login_required
def export_all():
    return _results_csv(None, "gamio-all-quizzes")


@bp.route("/quizzes/<int:quiz_id>/export/")
@login_required
def export_quiz(quiz_id):
    quiz = _own_quiz(quiz_id)
    if not quiz:
        flash("Quiz not found.", "error")
        return redirect(url_for("main.scoreboard"))
    safe = "".join(ch if ch.isalnum() else "-" for ch in quiz["title"])[:40].strip("-") or "quiz"
    return _results_csv(quiz_id, f"gamio-{safe}")