"""ProfileController (Person A, Phase 5) - FR-03 / UC-04: users change their own name and password.
Role, university ID and email are NOT editable here (only the fields below are ever read)."""
from flask import Blueprint, current_app, flash, render_template, request, session, redirect, url_for

from ..extensions import db
from ..utils.security import current_user, log_audit, login_required

bp = Blueprint("profile", __name__)


@bp.route("/profile")
@login_required
def view_profile():
    return render_template("profile.html")


@bp.route("/profile/name", methods=["POST"])
@login_required
def update_name():
    user = current_user()
    name = " ".join((request.form.get("full_name") or "").split())
    if not name or len(name) > 100:
        flash("Please enter your name (up to 100 characters).", "danger")
        return render_template("profile.html"), 400
    if name != user.full_name:
        user.full_name = name
        log_audit("PROFILE_UPDATED", "USER", user.user_id, {"field": "full_name"}, commit=False)
        db.session.commit()
    flash("Your name has been updated.", "success")
    return redirect(url_for("profile.view_profile"))


@bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    user = current_user()
    current_pw = request.form.get("current_password") or ""
    new_pw = request.form.get("new_password") or ""
    confirm = request.form.get("confirm_password") or ""
    min_len = current_app.config["MIN_PASSWORD_LENGTH"]

    error = None
    if not user.check_password(current_pw):
        error = "The current password is incorrect."
    elif len(new_pw) < min_len:
        error = f"The new password must be at least {min_len} characters."
    elif new_pw != confirm:
        error = "The new passwords do not match."
    elif new_pw == current_pw:
        error = "The new password must be different from the current one."
    if error:
        log_audit("PASSWORD_CHANGE_REFUSED", "USER", user.user_id, None)
        flash(error, "danger")
        return render_template("profile.html"), 400

    user.set_password(new_pw)
    user.reset_token_hash = None            # any pending reset link is void
    user.reset_token_expires_at = None
    log_audit("PASSWORD_CHANGED", "USER", user.user_id, commit=False)
    db.session.commit()
    # Every OTHER session of this user is now void (fingerprint changed); keep this one.
    session["fp"] = user.session_fingerprint()
    flash("Your password has been changed.", "success")
    return redirect(url_for("profile.view_profile"))
