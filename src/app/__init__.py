"""Application factory (skeleton owned by Person A).

MVC layout:  models/ (Model)  ·  templates/ + static/ (View)  ·  controllers/ (Controller)
"""
import click
import hmac
import os
import tempfile

from flask import Flask, flash, redirect, render_template, request, session, url_for, abort

from .config import Config, resolve_config
from .extensions import db, server_session
from .utils.clock import now


def create_app(config_name=None):
    """Flask Application Factory (Bonus 1B).

    Accepts a profile name ('development', 'testing', 'production'), a config
    class/object (e.g., TestingConfig / TestConfig), or None (reads APP_CONFIG).
    """
    app = Flask(__name__)
    app.config.from_object(resolve_config(config_name))

    session_dir = app.config.get("SESSION_FILE_DIR")
    if not session_dir or app.config.get("TESTING"):
        session_dir = tempfile.mkdtemp(prefix="quiz_sessions_")
        app.config["SESSION_FILE_DIR"] = session_dir
    os.makedirs(session_dir, exist_ok=True)

    db.init_app(app)

    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    @event.listens_for(Engine, "connect")
    def _sqlite_foreign_keys(dbapi_conn, _record):
        # SQLite ignores FOREIGN KEYs unless asked; MySQL/InnoDB always enforces them.
        if dbapi_conn.__class__.__module__.startswith("sqlite3"):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    server_session.init_app(app)

    from . import models  # noqa: F401  (registers all tables)
    from .utils.security import current_user, csrf_token

    # ---------------- request hooks (Controller layer) ----------------
    @app.before_request
    def enforce_idle_timeout_and_csrf():
        # NFR-02: 30 minutes without interaction -> session ends (server clock)
        if request.endpoint in ("static", None):
            return
        if "user_id" in session:
            last = session.get("last_activity")
            limit = app.config["IDLE_TIMEOUT_MINUTES"] * 60
            if last is not None and (now().timestamp() - last) > limit:
                session.clear()
                flash("Your session expired because of inactivity. Please log in again.", "warning")
                return redirect(url_for("auth.login"))
            session["last_activity"] = now().timestamp()

        # CSRF protection for every state-changing request
        if app.config.get("CSRF_ENABLED") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
            if not hmac.compare_digest(str(sent), str(session.get("_csrf", ""))):
                abort(400)

    @app.context_processor
    def inject_globals():
        return {"csrf_token": csrf_token, "current_user": current_user()}

    # ---------------- friendly errors, no stack traces (NFR-03) ----------------
    def _error(code, title, message):
        return render_template("errors/error.html", code=code, title=title, message=message), code

    @app.errorhandler(400)
    def bad_request(_e):
        return _error(400, "Bad request", "The request could not be processed. Please go back and try again.")

    @app.errorhandler(403)
    def forbidden(_e):
        return _error(403, "Access denied", "You do not have permission to open this page.")

    @app.errorhandler(404)
    def not_found(_e):
        return _error(404, "Page not found", "The page you are looking for does not exist.")

    @app.errorhandler(500)
    def server_error(_e):
        db.session.rollback()
        return _error(500, "Something went wrong", "An unexpected error occurred. Please try again later.")

    from .controllers import register_controllers
    register_controllers(app)

    # ---------------- CLI ----------------
    @app.cli.command("init-db")
    def init_db_command():
        """Create all tables."""
        db.create_all()
        print("Database initialised.")

    @app.cli.command("seed")
    def seed_command():
        """Create the first administrator + demo data (see seed.py)."""
        from .seed import seed_demo_data
        db.create_all()
        seed_demo_data()
        print("Seed data loaded.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--name", prompt="Full name")
    @click.password_option()
    def create_admin_command(email, name, password):
        """Create the first administrator at deployment (SRS A-2)."""
        from .models import Administrator
        db.create_all()
        email = email.strip().lower()
        if len(password) < app.config["MIN_PASSWORD_LENGTH"]:
            raise click.ClickException("Password is too short.")
        if Administrator.query.filter_by(email=email).first():
            raise click.ClickException("An account with this email already exists.")
        admin = Administrator(full_name=name, email=email)
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        print("Administrator created.")

    return app
