"""
Flask Application Entry Point for Part C (Quiz Taking & Auto-Grading: FR-11 to FR-15).

Includes a lightweight `/demo/login-student` helper route so Part C can be tested
and demonstrated standalone before merging with teammates' Authentication branch.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, jsonify, redirect, session, url_for

from src.controllers.attempt_controller import attempt_bp, auto_submit_expired_attempts
from src.core.db_singleton import DatabaseConnection


def create_app(testing: bool = False) -> Flask:
    base_src = Path(__file__).resolve().parent
    app = Flask(
        __name__,
        template_folder=str(base_src / "templates"),
        static_folder=str(base_src / "static"),
    )
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "csai203-dev-secret")
    app.config["TESTING"] = testing

    # Initialize Singleton DB (in-memory SQLite when testing)
    if testing:
        DatabaseConnection.reset_instance()
        db = DatabaseConnection(engine="sqlite", sqlite_path=":memory:")
        db.init_sqlite_schema()
    else:
        db = DatabaseConnection()
        if db.engine == "sqlite":
            db.init_sqlite_schema()

    app.register_blueprint(attempt_bp)

    @app.route("/", methods=["GET"])
    def index() -> Any:
        return redirect(url_for("demo_login_student"))

    @app.route("/api/health", methods=["GET"])
    def health() -> Any:
        return jsonify({"status": "ok", "db_engine": db.engine}), 200

    @app.route("/demo/login-student", methods=["GET"])
    def demo_login_student() -> Any:
        """Demo helper: logs in the seeded student and opens Quiz 1."""
        student = db.fetchone("SELECT user_id, full_name FROM users WHERE role = 'STUDENT' LIMIT 1")
        quiz = db.fetchone("SELECT quiz_id FROM quizzes WHERE status = 'PUBLISHED' LIMIT 1")
        if not student or not quiz:
            return jsonify({"error": "Run `python -m src.database.seed` first."}), 404
        session["user_id"] = int(student["user_id"])
        session["role"] = "STUDENT"
        session["full_name"] = student["full_name"]
        return redirect(url_for("attempts.take_quiz_page", quiz_id=int(quiz["quiz_id"])))

    # Friendly error handlers (NFR-03: no raw stack traces)
    @app.errorhandler(404)
    def not_found(_e: Any) -> Any:
        return jsonify({"error": "Resource not found."}), 404

    @app.errorhandler(500)
    def server_error(_e: Any) -> Any:
        return jsonify({"error": "An unexpected server error occurred."}), 500

    # Background auto-submit scheduler (runs every 30s outside tests)
    if not testing:
        scheduler = BackgroundScheduler(daemon=True)
        scheduler.add_job(
            func=lambda: auto_submit_expired_attempts(),
            trigger="interval",
            seconds=30,
            id="auto_submit_expired",
            replace_existing=True,
            max_instances=1,
        )
        scheduler.start()

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
