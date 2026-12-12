"""Login guard, CSRF protection and one-time-code (OTP) helpers."""
import hashlib
import hmac
import json
import secrets
from functools import wraps

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from db import execute, query


# ---------------------------------------------------------------- login
def load_teacher():
    g.teacher = None
    teacher_id = session.get("teacher_id")
    if teacher_id:
        g.teacher = query("SELECT * FROM teachers WHERE id=%s", (teacher_id,), one=True)
        if g.teacher is None:
            session.pop("teacher_id", None)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.teacher is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def safe_next(target):
    """Only allow redirects to paths on this site."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


# ----------------------------------------------------------------- CSRF
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def check_csrf():
    """Reject form POSTs without a valid token. The JSON /api/ routes used by the game are exempt."""
    if request.method != "POST" or (request.blueprint == "api"):
        return
    sent = request.form.get("csrf_token", "")
    if not sent or not hmac.compare_digest(sent, session.get("_csrf", "")):
        abort(400, "Invalid or missing form token. Please go back, refresh the page, and try again.")


# ------------------------------------------------------------------ OTP
def _hash_code(code):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, str(code).encode(), hashlib.sha256).hexdigest()


def create_otp(purpose, email, payload):
    """Store a fresh hashed code. Returns (otp_id, plain_code)."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    minutes = current_app.config["OTP_MINUTES"]
    otp_id = execute(
        "INSERT INTO otp_codes (purpose, email, payload, code_hash, expires_at) "
        "VALUES (%s, %s, %s, %s, NOW() + INTERVAL %s MINUTE)",
        (purpose, email, json.dumps(payload), _hash_code(code), minutes),
    )
    return otp_id, code


def refresh_otp(otp_id):
    """Issue a new code for an existing row (resend). Returns the plain code."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    execute(
        "UPDATE otp_codes SET code_hash=%s, attempts=0, expires_at=NOW() + INTERVAL %s MINUTE WHERE id=%s",
        (_hash_code(code), current_app.config["OTP_MINUTES"], otp_id),
    )
    return code


def load_otp(otp_id, purpose):
    if not otp_id:
        return None
    row = query("SELECT * FROM otp_codes WHERE id=%s AND purpose=%s", (otp_id, purpose), one=True)
    if row:
        row["data"] = json.loads(row["payload"] or "{}")
    return row


def check_otp(row, entered):
    """Returns (ok, message). Counts the attempt, enforces expiry and the attempt limit."""
    if row is None:
        return False, "Your code expired. Please start again."
    live = query("SELECT (expires_at > NOW()) AS live FROM otp_codes WHERE id=%s", (row["id"],), one=True)
    if not live or not live["live"]:
        return False, "That code has expired. Please request a new one."
    if row["attempts"] >= current_app.config["OTP_MAX_ATTEMPTS"]:
        return False, "Too many incorrect tries. Please request a new code."
    execute("UPDATE otp_codes SET attempts = attempts + 1 WHERE id=%s", (row["id"],))
    if entered and hmac.compare_digest(_hash_code(entered), row["code_hash"]):
        return True, ""
    return False, "That 6-digit code doesn't match. Try again."


def delete_otp(otp_id):
    if otp_id:
        execute("DELETE FROM otp_codes WHERE id=%s", (otp_id,))


def flash_dev_code(sent, email, code, what="verification code"):
    """Tell the user a code was emailed; if email isn't available, show it on screen (dev only)."""
    if sent:
        flash(f"We sent a 6-digit {what} to {email}. Please check your inbox.", "success")
    elif current_app.config["SHOW_DEV_CODES"]:
        flash(f"Email isn't configured, so here is your {what}: {code} (development mode).", "info")
    else:
        flash("We couldn't send the email. Please try again later.", "error")
