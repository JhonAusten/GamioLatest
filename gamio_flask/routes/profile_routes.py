from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from constants import NUM_QUESTION_CHOICES, PER_TURN_CHOICES, SECONDS_CHOICES
from db import execute, query
from security import login_required
from utils import split_name

bp = Blueprint("profile", __name__)


@bp.route("/profile/", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action")
        tid = g.teacher["id"]
        if action == "account":
            full_name = " ".join(request.form.get("full_name", "").split())
            if not full_name:
                flash("Name can't be empty.", "error")
            elif query("SELECT id FROM teachers WHERE id<>%s AND (username=%s OR "
                       "TRIM(CONCAT(first_name, ' ', last_name))=%s)", (tid, full_name, full_name), one=True):
                flash("Another account already uses that name.", "error")
            else:
                first, last = split_name(full_name)
                execute("UPDATE teachers SET first_name=%s, last_name=%s WHERE id=%s", (first, last, tid))
                flash("Profile saved.", "success")
        elif action == "password":
            new = request.form.get("new_password", "")
            if not check_password_hash(g.teacher["password_hash"], request.form.get("current_password", "")):
                flash("Your current password is not correct.", "error")
            elif len(new) < 8:
                flash("The new password must be at least 8 characters.", "error")
            elif new != request.form.get("confirm_password", ""):
                flash("The new passwords don't match.", "error")
            else:
                execute("UPDATE teachers SET password_hash=%s WHERE id=%s", (generate_password_hash(new), tid))
                flash("Password changed.", "success")
        elif action == "defaults":
            n = request.form.get("pref_questions", type=int)
            s = request.form.get("pref_seconds", type=int)
            t = request.form.get("pref_per_turn", type=int)
            if n in NUM_QUESTION_CHOICES and s in SECONDS_CHOICES and t in PER_TURN_CHOICES:
                execute("UPDATE teachers SET pref_questions=%s, pref_seconds=%s, pref_per_turn=%s WHERE id=%s",
                        (n, s, t, tid))
                flash("Quiz defaults saved.", "success")
            else:
                flash("Please choose a value from each list.", "error")
        return redirect(url_for("profile.profile"))
    return render_template("profile.html", question_choices=NUM_QUESTION_CHOICES,
                           seconds_choices=SECONDS_CHOICES, per_turn_choices=PER_TURN_CHOICES)