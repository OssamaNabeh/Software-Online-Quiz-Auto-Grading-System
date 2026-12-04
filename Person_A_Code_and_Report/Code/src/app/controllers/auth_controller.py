"""AuthenticationController (Person A) - FR-01: login, logout, password reset, self-registration."""
import re

from flask import (Blueprint, current_app, flash, redirect, render_template, request,
                   session, url_for)

from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models.user import Student, User
from ..utils.clock import now
from ..utils.security import current_user, home_endpoint_for, log_audit, login_required

bp = Blueprint("auth", __name__)

DUMMY_HASH = generate_password_hash("not-a-real-password")
GENERIC_LOGIN_ERROR = "Invalid email or password, or the account is temporarily unavailable."
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_new_password(pw, confirm):
    min_len = current_app.config["MIN_PASSWORD_LENGTH"]
    if len(pw or "") < min_len:
        return f"Password must be at least {min_len} characters."
    if pw != confirm:
        return "Passwords do not match."
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    user = current_user()
    if user:
        return redirect(url_for(home_endpoint_for(user)))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        account = User.query.filter(db.func.lower(User.email) == email).first() if email else None
        cfg = current_app.config

        if account is None:
            # Same work + same message: never reveal which field was wrong
            check_password_hash(DUMMY_HASH, password)
            flash(GENERIC_LOGIN_ERROR, "danger")
            return render_template("auth/login.html"), 401

        if account.is_locked() or not account.is_active:
            log_audit("LOGIN_REFUSED", "USER", account.user_id,
                      {"locked": account.is_locked(), "active": account.is_active}, actor_id=None)
            flash(GENERIC_LOGIN_ERROR, "danger")
            return render_template("auth/login.html"), 401

        if not account.check_password(password):
            account.register_failed_login(cfg["MAX_FAILED_LOGINS"], cfg["LOCK_MINUTES"])
            locked = account.is_locked()
            log_audit("LOGIN_FAILED", "USER", account.user_id, {"locked_now": locked}, actor_id=None,
                      commit=False)
            db.session.commit()
            flash(GENERIC_LOGIN_ERROR, "danger")
            return render_template("auth/login.html"), 401

        account.register_successful_login()
        session.clear()  # new session on login (prevents session fixation)
        session["user_id"] = account.user_id
        session["fp"] = account.session_fingerprint()
        session["last_activity"] = now().timestamp()
        session.permanent = True
        log_audit("LOGIN_SUCCESS", "USER", account.user_id, actor_id=account.user_id)
        return redirect(url_for(home_endpoint_for(account)))

    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    uid = current_user().user_id
    log_audit("LOGOUT", "USER", uid, actor_id=uid)
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Students self-register (SRS A-2). Instructors are created by an administrator."""
    if request.method == "POST":
        f = request.form
        full_name = (f.get("full_name") or "").strip()
        email = (f.get("email") or "").strip().lower()
        university_id = (f.get("university_id") or "").strip()
        error = None
        if not full_name or len(full_name) > 100:
            error = "Please enter your full name (up to 100 characters)."
        elif not EMAIL_RE.match(email) or len(email) > 150:
            error = "Please enter a valid email address."
        elif not university_id or len(university_id) > 20:
            error = "Please enter your university ID."
        else:
            error = _validate_new_password(f.get("password"), f.get("confirm_password"))
        if not error and (User.query.filter(db.func.lower(User.email) == email).first()
                          or User.query.filter_by(university_id=university_id).first()):
            error = "An account with this email or university ID already exists."
        if error:
            flash(error, "danger")
            return render_template("auth/register.html", form=f), 400

        student = Student(full_name=full_name, email=email, university_id=university_id)
        student.set_password(f.get("password"))
        db.session.add(student)
        db.session.flush()
        log_audit("ACCOUNT_REGISTERED", "USER", student.user_id, actor_id=student.user_id, commit=False)
        db.session.commit()
        flash("Account created. You can log in now.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form={})


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        account = User.query.filter(db.func.lower(User.email) == email).first() if email else None
        if account is not None and account.is_active:
            token = account.issue_reset_token(current_app.config["RESET_TOKEN_MINUTES"])
            log_audit("PASSWORD_RESET_REQUESTED", "USER", account.user_id, actor_id=account.user_id,
                      commit=False)
            db.session.commit()
            link = url_for("auth.reset_password", token=token, _external=True)
            # Mail/console channel: in development the link is printed to the console.
            current_app.logger.warning("PASSWORD RESET LINK for %s: %s", account.email, link)
            if current_app.config.get("TESTING"):
                current_app.config["LAST_RESET_LINK"] = link
        # Same response whether or not the account exists
        flash("If this email is registered, a reset link has been sent (valid for one hour).", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/forgot_password.html")


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    account = User.find_by_reset_token(token)
    if account is None:
        flash("This reset link is invalid, expired or already used. Please request a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))
    if request.method == "POST":
        error = _validate_new_password(request.form.get("password"), request.form.get("confirm_password"))
        if error:
            flash(error, "danger")
            return render_template("auth/reset_password.html", token=token), 400
        account.consume_reset_token(request.form.get("password"))  # single use
        log_audit("PASSWORD_RESET_DONE", "USER", account.user_id, actor_id=account.user_id, commit=False)
        db.session.commit()
        flash("Your password has been changed. Please log in.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset_password.html", token=token)
