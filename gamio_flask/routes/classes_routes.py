import csv
import io
import secrets
import string

import pymysql
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from constants import COLOR_PALETTE, GRADE_LEVELS, PER_TURN_CHOICES, PLAYER_EMOJIS, PER_TURN_CHOICES
from db import execute, query, transaction
from routes.game_routes import start_game
from security import login_required
from utils import add_class_fields, grade_order

bp = Blueprint("classes", __name__)


def _own_class(class_id):
    row = query("SELECT * FROM school_classes WHERE id=%s AND teacher_id=%s", (class_id, g.teacher["id"]), one=True)
    return add_class_fields(row) if row else None


def teacher_classes():
    rows = query(
        "SELECT c.*, COUNT(s.id) AS student_count FROM school_classes c "
        "LEFT JOIN students s ON s.class_id = c.id WHERE c.teacher_id=%s "
        f"GROUP BY c.id ORDER BY {grade_order('c.grade')}, c.section", (g.teacher["id"],))
    return [add_class_fields(r) for r in rows]


# ================================================================= classes
@bp.route("/classes/", methods=["GET", "POST"])
@login_required
def classes():
    if request.method == "POST":
        grade = request.form.get("grade", "")
        section = request.form.get("section", "").strip()
        if grade not in GRADE_LEVELS or not section or len(section) > 80:
            flash("Please choose a grade and enter a section name.", "error")
        else:
            try:
                execute("INSERT INTO school_classes (teacher_id, grade, section) VALUES (%s, %s, %s)",
                        (g.teacher["id"], grade, section))
                flash(f"{grade} - {section} created.", "success")
            except pymysql.err.IntegrityError:
                flash("You already have a class with that grade and section.", "error")
        return redirect(url_for("classes.classes"))
    return render_template("classes.html", classes=teacher_classes(), grades=GRADE_LEVELS)


@bp.route("/classes/<int:class_id>/remove/", methods=["POST"])
@login_required
def remove_class(class_id):
    school_class = _own_class(class_id)
    if school_class:
        execute("DELETE FROM school_classes WHERE id=%s", (class_id,))  # students cascade
        flash(f"{school_class['display_name']} removed.", "success")
    return redirect(url_for("classes.classes"))

# ========================================================= import students
def _names_from_file(filename, data):
    """Student names from a .csv, .xlsx or .txt file: one student per row."""
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext == "xlsx":
        from openpyxl import load_workbook
        sheet = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
        rows = [["" if v is None else str(v) for v in row] for row in sheet.iter_rows(values_only=True)]
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")  # CSV saved by Excel with "ñ"
        rows = list(csv.reader(io.StringIO(text))) if ext == "csv" else [[line] for line in text.splitlines()]
    rows = [[" ".join(cell.split()) for cell in row] for row in rows]
    rows = [row for row in rows if any(row)]
    if not rows:
        return []
    header = [cell.lower() for cell in rows[0]]
    if "first name" in header and "last name" in header:
        first, last = header.index("first name"), header.index("last name")
        return [f"{r[first]} {r[last]}".strip() for r in rows[1:] if len(r) > max(first, last)]
    column = next((i for i, h in enumerate(header) if h in ("name", "student name", "full name")), None)
    if column is not None:
        rows = rows[1:]
    column = column or 0
    return [r[column] for r in rows if len(r) > column and r[column]]


@bp.route("/classes/<int:class_id>/import-students/", methods=["POST"])
@login_required
def import_students(class_id):
    school_class = _own_class(class_id)
    if not school_class:
        return redirect(url_for("classes.classes"))
    back = redirect(url_for("classes.class_detail", class_id=class_id))

    file = request.files.get("students_file")
    if not file or not file.filename.lower().endswith((".csv", ".xlsx", ".txt")):
        flash("Please choose a CSV, Excel (.xlsx) or text file.", "error")
        return back
    try:
        names = _names_from_file(file.filename, file.read())
    except Exception as exc:
        print("[import] could not read the file:", exc)
        flash("That file could not be read.", "error")
        return back
    if not names:
        flash("No names were found in that file.", "error")
        return back
    if len(names) > 200:
        flash("That file has more than 200 names. Please check that it is a class list.", "error")
        return back

    roster = query("SELECT name, color_name FROM students WHERE class_id=%s", (class_id,))
    existing = {s["name"].casefold() for s in roster}
    used = {s["color_name"] for s in roster}
    added = skipped = 0
    with transaction() as cur:
        for name in names:
            name = name[:120]
            if name.casefold() in existing:
                skipped += 1
                continue
            free = [c for c in COLOR_PALETTE if c[0] not in used]
            color_name, color_hex = free[0] if free else COLOR_PALETTE[(len(roster) + added) % len(COLOR_PALETTE)]
            cur.execute(
                "INSERT INTO students (teacher_id, class_id, name, grade, gender, color_name, color_hex) "
                "VALUES (%s, %s, %s, %s, '', %s, %s)",
                (g.teacher["id"], class_id, name, school_class["grade"], color_name, color_hex))
            existing.add(name.casefold())
            used.add(color_name)
            added += 1
    flash(f"{added} student(s) added." + (f" {skipped} already in the list, skipped." if skipped else ""), "success")
    return back


@bp.route("/classes/<int:class_id>/sessions/<int:session_id>/end/", methods=["POST"])
@login_required
def end_session(class_id, session_id):
    execute("UPDATE game_sessions SET is_active=0, ended_at=NOW() WHERE id=%s AND teacher_id=%s AND is_active=1",
            (session_id, g.teacher["id"]))
    flash("Session ended.", "success")
    return redirect(url_for("classes.class_detail", class_id=class_id))

# ============================================================ class detail
@bp.route("/classes/<int:class_id>/", methods=["GET", "POST"])
@login_required
def class_detail(class_id):
    school_class = _own_class(class_id)
    if not school_class:
        flash("Class not found.", "error")
        return redirect(url_for("classes.classes"))

    roster = query("SELECT * FROM students WHERE class_id=%s ORDER BY name", (class_id,))
    form_values = {"name": ""}

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        form_values = {"name": name}
        if not name or len(name) > 120:
            flash("Please enter the student's name.", "error")
        else:
            used = {s["color_name"] for s in roster}
            free = [c for c in COLOR_PALETTE if c[0] not in used]
            # more students than palette colors: colors repeat (they are only a visual tag)
            color_name, color_hex = free[0] if free else COLOR_PALETTE[len(roster) % len(COLOR_PALETTE)]
            execute(
                "INSERT INTO students (teacher_id, class_id, name, grade, gender, color_name, color_hex) "
                "VALUES (%s, %s, %s, %s, '', %s, %s)",
                (g.teacher["id"], class_id, name, school_class["grade"], color_name, color_hex))
            flash(f"{name} was added.", "success")
            return redirect(url_for("classes.class_detail", class_id=class_id))

    quizzes = query(
        "SELECT id, title, level_group, "
        "(SELECT COUNT(*) FROM questions WHERE quiz_id=quizzes.id) AS question_count "
        "FROM quizzes WHERE teacher_id=%s AND is_published=1 "
        "ORDER BY created_at DESC", (g.teacher["id"],))

    sessions = query(
        "SELECT DISTINCT gs.id, gs.code, gs.created_at, gs.questions_per_turn, q.title AS quiz_title "
        "FROM game_sessions gs JOIN quizzes q ON q.id = gs.quiz_id "
        "JOIN session_students ss ON ss.session_id = gs.id JOIN students st ON st.id = ss.student_id "
        "WHERE gs.teacher_id=%s AND gs.is_active=1 AND st.class_id=%s ORDER BY gs.created_at DESC",
        (g.teacher["id"], class_id))

    return render_template(
        "class_detail.html", school_class=school_class, roster=roster, form_values=form_values,
        quizzes=quizzes, active_sessions=sessions, per_turn_choices=PER_TURN_CHOICES,
        player_emojis=PLAYER_EMOJIS)


@bp.route("/classes/<int:class_id>/students/<int:student_id>/remove/", methods=["POST"])
@login_required
def remove_student(class_id, student_id):
    if _own_class(class_id):
        student = query("SELECT name FROM students WHERE id=%s AND class_id=%s AND teacher_id=%s",
                        (student_id, class_id, g.teacher["id"]), one=True)
        if student:
            execute("DELETE FROM students WHERE id=%s", (student_id,))
            flash(f"{student['name']} removed.", "success")
    return redirect(url_for("classes.class_detail", class_id=class_id))


# ============================================================ start session
def _new_code():
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(6))


@bp.route("/classes/<int:class_id>/start-session/", methods=["POST"])
@login_required
def start_session(class_id):
    school_class = _own_class(class_id)
    if not school_class:
        return redirect(url_for("classes.classes"))
    back = redirect(url_for("classes.class_detail", class_id=class_id))

    quiz = query(
        "SELECT id FROM quizzes WHERE id=%s AND teacher_id=%s AND is_published=1",
        (request.form.get("quiz", 0), g.teacher["id"]), one=True)
    if not quiz:
        flash("Choose a published quiz.", "error")
        return back

    students = query("SELECT id FROM students WHERE class_id=%s", (class_id,))
    if not students:
        flash("Add students to this class before starting a session.", "error")
        return back

    per_turn = request.form.get("questions_per_turn", 1, type=int)
    total = query("SELECT COUNT(*) AS n FROM questions WHERE quiz_id=%s", (quiz["id"],), one=True)["n"]
    if not 1 <= per_turn <= total:
        per_turn = 1

    for _ in range(10):  # retry in the unlikely event of a code collision
        code = _new_code()
        try:
            with transaction() as cur:
                cur.execute("INSERT INTO game_sessions (teacher_id, quiz_id, code, questions_per_turn) "
                            "VALUES (%s, %s, %s, %s)",
                            (g.teacher["id"], quiz["id"], code, per_turn))
                session_id = cur.lastrowid
                cur.executemany("INSERT INTO session_students (session_id, student_id) VALUES (%s, %s)",
                                [(session_id, s["id"]) for s in students])
            # open the game on this computer; its menu finds this new session by itself
            message, category = start_game()
            if category == "error":
                flash(f"Session started. Code: {code}. But the game could not be opened: {message}", "error")
            elif category == "info":
                flash(f"Session started. Code: {code}. Switching to the game...", "success")
            else:
                flash(f"Session started. Code: {code}. Opening the game...", "success")
            return back
        except pymysql.err.IntegrityError:
            continue
    flash("Could not create a session code. Please try again.", "error")
    return back
