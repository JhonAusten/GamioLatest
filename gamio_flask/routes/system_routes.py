"""Routes the installed program needs: an 'is this Gamio?' check and Quit."""
from flask import Blueprint, current_app, flash, jsonify, redirect, request, url_for

from security import login_required

bp = Blueprint("system", __name__)

GOODBYE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>Gamio closed</title>
<meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
<body style="font-family:Segoe UI,Arial,sans-serif;background:#f3f6f4;color:#135E4B;text-align:center;padding-top:18vh">
<h1>Gamio is closing</h1>
<p>Your quizzes, students and scores are saved. You can close this tab.</p>
<p>To use Gamio again, open it from the desktop icon.</p>
</body></html>"""


@bp.get("/gamio-ping")
def ping():
    return jsonify({"app": "gamio"})


@bp.post("/quit/")
@login_required
def quit_gamio():
    hook = current_app.config.get("SHUTDOWN_HOOK")
    if request.remote_addr not in ("127.0.0.1", "::1") or hook is None:
        flash("Quit is only available in the installed Gamio program.", "error")
        return redirect(url_for("main.dashboard"))
    hook()
    return GOODBYE