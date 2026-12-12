import pymysql
from flask import (Blueprint, current_app, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from constants import HOME_WEEKLY_LEADERS
from db import execute, query
from mailer import send_otp_email
from security import (check_otp, create_otp, delete_otp, flash_dev_code, load_otp,
                      refresh_otp, safe_next)
from utils import split_name, valid_email

bp = Blueprint("auth", __name__)


@bp.route("/")
def home():
    if g.teacher:
        return redirect(url_for("main.dashboard"))
    return render_template("home.html", weekly_leaders=HOME_WEEKLY_LEADERS)


# =================================================================== signup
def _validate_signup(form):
    values = {k: form.get(k, "").strip() for k in ("full_name", "email")}
    password, confirm = form.get("password", ""), form.get("confirm_password", "")
    errors = {}
    name = " ".join(values["full_name"].split())   # tidy extra spaces
    values["full_name"] = name
    if not name:
        errors["full_name"] = "Enter your name."
    elif len(name) > 150:
        errors["full_name"] = "That name is too long."
    elif query("SELECT id FROM teachers WHERE username=%s OR TRIM(CONCAT(first_name, ' ', last_name))=%s",
               (name, name), one=True):
        errors["full_name"] = "An account with that name already exists. Add a middle initial, or sign in instead."
    if not values["email"]:
        errors["email"] = "Email is required. We send your verification code there."
    elif not valid_email(values["email"]):
        errors["email"] = "Enter a valid email address."
    elif query("SELECT id FROM teachers WHERE email=%s", (values["email"],), one=True):
        errors["email"] = "An account with that email already exists."
    if len(password) < 8:
        errors["password"] = "Password must be at least 8 characters."
    elif password != confirm:
        errors["confirm_password"] = "Passwords don't match."
    return values, password, errors


@bp.route("/signup/", methods=["GET", "POST"])
def signup():
    if g.teacher:
        return redirect(url_for("main.dashboard"))

    otp = load_otp(session.get("signup_otp"), "signup")
    if session.get("signup_otp") and otp is None:
        session.pop("signup_otp", None)

    if request.method == "POST":
        action = request.form.get("action")

        # ---- step 2 actions ----
        if otp and action == "verify_code":
            entered = "".join(request.form.get(f"d{i}", "") for i in range(6)).strip()
            ok, message = check_otp(otp, entered)
            if not ok:
                flash(message, "error")
                return redirect(url_for("auth.signup"))
            data = otp["data"]
            first, last = split_name(data["full_name"])
            try:
                # the name is the login name, so it goes in the (unique) username column too
                execute(
                    "INSERT INTO teachers (username, email, password_hash, first_name, last_name) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (data["full_name"], data["email"], data["password_hash"], first, last),
                )
            except pymysql.err.IntegrityError:
                delete_otp(otp["id"])
                session.pop("signup_otp", None)
                flash("That name was just taken. Please use a different name.", "error")
                return redirect(url_for("auth.signup"))
            delete_otp(otp["id"])
            session.pop("signup_otp", None)
            flash(f"Account created for {first}! You can now sign in.", "success")
            return redirect(url_for("auth.login"))

        if otp and action == "resend_code":
            code = refresh_otp(otp["id"])
            sent, _ = send_otp_email(otp["email"], code, "signup")
            flash_dev_code(sent, otp["email"], code)
            return redirect(url_for("auth.signup"))

        if otp and action == "edit_info":
            values = {k: v for k, v in otp["data"].items() if k != "password_hash"}
            delete_otp(otp["id"])
            session.pop("signup_otp", None)
            return render_template("signup.html", step=1, values=values, errors={})

        # ---- step 1: validate the form, then send the code ----
        values, password, errors = _validate_signup(request.form)
        if errors:
            return render_template("signup.html", step=1, values=values, errors=errors)
        if otp:  # a new submission replaces any unfinished one
            delete_otp(otp["id"])
        payload = dict(values, password_hash=generate_password_hash(password))
        otp_id, code = create_otp("signup", values["email"], payload)
        session["signup_otp"] = otp_id
        sent, _ = send_otp_email(values["email"], code, "signup")
        flash_dev_code(sent, values["email"], code)
        return redirect(url_for("auth.signup"))

    if otp:
        return render_template("signup.html", step=2, email=otp["email"])
    return render_template("signup.html", step=1, values={}, errors={})


# ==================================================================== login
@bp.route("/login/", methods=["GET", "POST"])
def login():
    if g.teacher:
        return redirect(url_for("main.dashboard"))
    error = None
    ident = ""
    if request.method == "POST":
        ident = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        # the name or the email works; if two accounts ever share a name, the password decides which one
        matches = query(
            "SELECT * FROM teachers WHERE username=%s OR email=%s "
            "OR TRIM(CONCAT(first_name, ' ', last_name))=%s LIMIT 10", (ident, ident, ident)) if ident else []
        teacher = next((t for t in matches if check_password_hash(t["password_hash"], password)), None)
        if teacher:
            session.clear()
            session["teacher_id"] = teacher["id"]
            session.permanent = True
            return redirect(safe_next(request.args.get("next")) or url_for("main.dashboard"))
        error = "Invalid name/email or password."
    return render_template("login.html", error=error, ident=ident)


@bp.route("/logout/")
def logout():
    session.clear()
    return redirect(url_for("auth.home"))


# ========================================================== forgot password
def _send_reset_email(teacher, code, new=False):
    """Email the code to the account owner. In development, show it if email isn't set up."""
    if not (teacher and teacher["email"]):
        return
    sent, _ = send_otp_email(teacher["email"], code, "reset")
    if not sent and current_app.config["SHOW_DEV_CODES"]:
        label = "new reset code" if new else "reset code"
        flash(f"Email isn't configured, so here is your {label}: {code} (development mode).", "info")


@bp.route("/forgot-password/", methods=["GET", "POST"])
def forgot_password():
    otp = load_otp(session.get("reset_otp"), "reset")
    if session.get("reset_otp") and otp is None:
        session.pop("reset_otp", None)
        session.pop("reset_ok", None)
    verified = bool(otp) and session.get("reset_ok") == otp["id"]

    step = 4 if session.get("reset_done") else (3 if verified else (2 if otp else 1))

    if request.method == "POST":
        action = request.form.get("action")

        if action == "send_code" and step == 1:
            ident = request.form.get("email", "").strip()
            if not ident:
                flash("Enter your email or name.", "error")
                return redirect(url_for("auth.forgot_password"))
            teacher = query("SELECT id, email FROM teachers WHERE username=%s OR email=%s "
                            "OR TRIM(CONCAT(first_name, ' ', last_name))=%s LIMIT 1",
                            (ident, ident, ident), one=True)
            otp_id, code = create_otp("reset", ident, {"teacher_id": teacher["id"] if teacher else None})
            _send_reset_email(teacher, code)
            session["reset_otp"] = otp_id
            # same message whether or not the account exists, so this page never reveals who has one
            flash("If an account matches, we sent a 6-digit reset code to its email.", "success")
            return redirect(url_for("auth.forgot_password"))

        if action == "resend_code" and step == 2:
            code = refresh_otp(otp["id"])
            teacher_id = otp["data"].get("teacher_id")
            teacher = query("SELECT email FROM teachers WHERE id=%s", (teacher_id,), one=True) if teacher_id else None
            _send_reset_email(teacher, code, new=True)
            flash("If an account matches, we sent a new 6-digit reset code.", "success")
            return redirect(url_for("auth.forgot_password"))

        if action == "verify_code" and step == 2:
            entered = "".join(request.form.get(f"d{i}", "") for i in range(6)).strip()
            ok, message = check_otp(otp, entered)
            if ok and otp["data"].get("teacher_id"):
                session["reset_ok"] = otp["id"]
            else:
                flash(message or "That 6-digit code doesn't match. Try again.", "error")
            return redirect(url_for("auth.forgot_password"))

        if action == "change_password" and step == 3:
            pw1, pw2 = request.form.get("password1", ""), request.form.get("password2", "")
            if len(pw1) < 8:
                flash("Password must be at least 8 characters.", "error")
            elif pw1 != pw2:
                flash("Passwords don't match.", "error")
            else:
                execute("UPDATE teachers SET password_hash=%s WHERE id=%s",
                        (generate_password_hash(pw1), otp["data"]["teacher_id"]))
                delete_otp(otp["id"])
                session.pop("reset_otp", None)
                session.pop("reset_ok", None)
                session["reset_done"] = True
                flash("Password reset successfully! Please sign in.", "success")
            return redirect(url_for("auth.forgot_password"))

        if action == "restart":
            for key in ("reset_otp", "reset_ok", "reset_done"):
                session.pop(key, None)
            return redirect(url_for("auth.login"))

        return redirect(url_for("auth.forgot_password"))

    return render_template("forgot_password.html", step=step)
