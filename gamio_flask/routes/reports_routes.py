from flask import Blueprint, g, render_template, request, session

from constants import PASSING_SCORE
from db import query
from routes.classes_routes import teacher_classes
from security import login_required
from utils import date_filter, round_avg

bp = Blueprint("reports", __name__)


def _pick_class(session_key):
    """The class chosen in the dropdown, remembered per page. Defaults to the first class that has students."""
    classes = teacher_classes()
    wanted = request.args.get("class") or session.get(session_key)
    current = next((c for c in classes if str(c["id"]) == str(wanted)), None)
    if current is None:
        current = next((c for c in classes if c["student_count"] > 0), classes[0] if classes else None)
    session[session_key] = current["id"] if current else None
    return classes, current


@bp.route("/leaderboard/")
@login_required
def leaderboard():
    classes, current = _pick_class("leaderboard_class")
    rows = query("SELECT name, points, badges FROM students WHERE class_id=%s ORDER BY points DESC, name",
                 (current["id"],)) if current else []
    return render_template("leaderboard.html", classes=classes, current_class=current, rows=rows)


def _quiz_choices():
    return query("SELECT id, title FROM quizzes WHERE teacher_id=%s AND is_published=1 ORDER BY title",
                 (g.teacher["id"],))


@bp.route("/student-scores/")
@login_required
def student_scores():
    classes, current = _pick_class("studentscores_class")
    date_sql, date_args, date_from, date_to = date_filter("a2.played_at")
    quiz_id = request.args.get("quiz", type=int)
    quiz_sql = " AND a2.quiz_id = %s" if quiz_id else ""
    rows = []
    if current:
        rows = query(
            "SELECT s.name, a.score, a.played_at, q.title AS quiz FROM students s "
            "LEFT JOIN quiz_attempts a ON a.id = (SELECT a2.id FROM quiz_attempts a2 WHERE a2.student_id = s.id"
            + date_sql + quiz_sql +
            " ORDER BY a2.played_at DESC, a2.id DESC LIMIT 1) "
            "LEFT JOIN quizzes q ON q.id = a.quiz_id WHERE s.class_id=%s ORDER BY s.name",
            tuple(date_args + ([quiz_id] if quiz_id else []) + [current["id"]]))
        for r in rows:
            r["quiz"] = r["quiz"] or "\u2014"
            r["status"] = None if r["score"] is None else ("Great" if r["score"] >= PASSING_SCORE else "Needs Support")
    return render_template("student_scores.html", classes=classes, current_class=current, rows=rows,
                           date_from=date_from, date_to=date_to, filter_quizzes=_quiz_choices(), selected_quiz=quiz_id)


@bp.route("/performance/")
@login_required
def performance():
    classes, current = _pick_class("performance_class")
    date_sql, date_args, date_from, date_to = date_filter("a.played_at")
    quiz_id = request.args.get("quiz", type=int)
    quiz_sql = " AND a.quiz_id = %s" if quiz_id else ""
    rows = []
    if current:
        data = query(
            "SELECT s.name, AVG(a.score) AS avg_score FROM students s "
            "JOIN quiz_attempts a ON a.student_id = s.id WHERE s.class_id=%s" + date_sql + quiz_sql +
            " GROUP BY s.id, s.name ORDER BY s.name",
            tuple([current["id"]] + date_args + ([quiz_id] if quiz_id else [])))
        rows = [{"name": r["name"], "pct": round_avg(r["avg_score"])} for r in data]
    return render_template("performance.html", classes=classes, current_class=current, rows=rows,
                           date_from=date_from, date_to=date_to, filter_quizzes=_quiz_choices(), selected_quiz=quiz_id)
