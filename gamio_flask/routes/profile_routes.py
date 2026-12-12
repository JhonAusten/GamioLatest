from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from constants import NUM_QUESTION_CHOICES, PER_TURN_CHOICES, SECONDS_CHOICES
from db import execute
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
            full_name = request.form.get("full_name", "").strip()
            class_name = request.form.get("class_name", "").strip()
            if not full_name or not class_name:
                flash("Name and class/section can't be empty.", "error")
            else:
                first, last = split_name(full_name)
                execute("UPDATE teachers SET first_name=%s, last_name=%s, class_name=%s WHERE id=%s",
                        (first, last, class_name, tid))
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