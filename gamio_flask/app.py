from datetime import timedelta
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request

from config import Config
from db import close_db
from security import check_csrf, csrf_token, load_teacher
from utils import pluralize, timesince


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=12)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    app.teardown_appcontext(close_db)

    @app.before_request
    def _before():
        if request.endpoint == "static":
            return None
        load_teacher()
        return check_csrf()

    @app.context_processor
    def _inject():
        teacher = getattr(g, "teacher", None)
        return {
            "csrf_token": csrf_token,
            "current_teacher": teacher,
            "teacher_name": (teacher["first_name"] or teacher["username"]) if teacher else "",
        }

    app.add_template_filter(pluralize, "pluralize")
    app.add_template_filter(timesince, "timesince")

    from routes import (api_routes, auth_routes, classes_routes, game_routes, main_routes,
                        profile_routes, reports_routes, system_routes)
    for module in (auth_routes, main_routes, classes_routes, reports_routes, api_routes, game_routes,
                   profile_routes, system_routes):
        app.register_blueprint(module.bp)

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def _error(err):
        code = getattr(err, "code", 500)
        messages = {400: getattr(err, "description", "Bad request."), 404: "We couldn't find that page.",
                    413: "That file is too large (the limit is 20 MB).", 500: "Something went wrong on our side."}
        message = messages.get(code, "Something went wrong.")
        if request.path.startswith("/api/"):
            return jsonify({"error": message}), code
        return render_template("error.html", code=code, message=message), code

    return app


app = create_app()
