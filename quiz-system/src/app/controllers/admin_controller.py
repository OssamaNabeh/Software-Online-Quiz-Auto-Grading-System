"""AdminController (Person A, Phase 5) - FR-03 administrator functions (UC-05, assumption A-3):
create instructors, change roles, (de)activate accounts, refuse deletion of accounts with history,
reassign a quiz to another instructor. Every change writes an audit record.
The administrator can NOT authorize attempts, release or change grades (A-3): no such route exists here."""
import re

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import or_

from ..extensions import db
from ..models.account_rules import account_has_history, role_change_blockers
from ..models.quiz import Quiz
from ..models.user import ROLES, Instructor, User
from ..utils.security import current_user, log_audit, roles_required

bp = Blueprint("admin", __name__, url_prefix="/admin")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _target_or_404(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    return user


def _back():
    return redirect(url_for("admin.users"))


@bp.route("/users")
@roles_required("ADMIN")
def users():
    role = request.args.get("role", "")
    status = request.args.get("status", "")
    text = (request.args.get("q") or "").strip()
    query = User.query
    if role in ROLES:
        query = query.filter(User.role == role)
    if status in ("ACTIVE", "DEACTIVATED"):
        query = query.filter(User.account_status == status)
    if text:
        like = f"%{text}%"
        query = query.filter(or_(User.full_name.ilike(like), User.email.ilike(like),
                                 User.university_id.ilike(like)))
    rows = query.order_by(User.role, User.full_name).limit(200).all()
    return render_template("admin_users.html", users=rows, roles=ROLES,
                           f_role=role, f_status=status, f_q=text)


@bp.route("/users/create-instructor", methods=["POST"])
@roles_required("ADMIN")
def create_instructor():
    name = " ".join((request.form.get("full_name") or "").split())
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    min_len = current_app.config["MIN_PASSWORD_LENGTH"]

    error = None
    if not name or len(name) > 100:
        error = "Please enter the instructor's name (up to 100 characters)."
    elif not EMAIL_RE.match(email) or len(email) > 150:
        error = "Please enter a valid email address."
    elif len(password) < min_len:
        error = f"The initial password must be at least {min_len} characters."
    elif User.query.filter(db.func.lower(User.email) == email).first():
        error = "An account with this email already exists."
    if error:
        flash(error, "danger")
        return _back()

    instructor = Instructor(full_name=name, email=email)
    instructor.set_password(password)
    db.session.add(instructor)
    db.session.flush()
    log_audit("INSTRUCTOR_CREATED", "USER", instructor.user_id, {"email": email}, commit=False)
    db.session.commit()
    flash(f"Instructor account created for {email}.", "success")
    return _back()


@bp.route("/users/<int:user_id>/role", methods=["POST"])
@roles_required("ADMIN")
def set_role(user_id):
    user = _target_or_404(user_id)
    new_role = request.form.get("role")
    if new_role not in ROLES:
        flash("Please choose a valid role.", "danger")
    elif user.user_id == current_user().user_id:
        flash("You cannot change your own role.", "danger")
    else:
        blocker = role_change_blockers(user, new_role)
        if blocker:
            flash(blocker, "danger")
        else:
            old_role = user.role
            # role is the discriminator of the users table: update it with one UPDATE statement
            User.query.filter(User.user_id == user.user_id).update({"role": new_role}, synchronize_session=False)
            log_audit("ROLE_CHANGED", "USER", user.user_id, {"from": old_role, "to": new_role}, commit=False)
            db.session.commit()
            flash("Role changed.", "success")
    return _back()


@bp.route("/users/<int:user_id>/status", methods=["POST"])
@roles_required("ADMIN")
def set_status(user_id):
    user = _target_or_404(user_id)
    status = request.form.get("status")
    if status not in ("ACTIVE", "DEACTIVATED"):
        flash("Invalid status.", "danger")
    elif user.user_id == current_user().user_id:
        flash("You cannot deactivate your own account.", "danger")
    elif user.account_status == status:
        flash("The account already has this status.", "warning")
    else:
        user.account_status = status
        log_audit("ACCOUNT_ACTIVATED" if status == "ACTIVE" else "ACCOUNT_DEACTIVATED",
                  "USER", user.user_id, commit=False)
        db.session.commit()
        flash("Account activated." if status == "ACTIVE" else
              "Account deactivated. The user can no longer log in; history is kept.", "success")
    return _back()


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
@roles_required("ADMIN")
def delete_user(user_id):
    user = _target_or_404(user_id)
    if user.user_id == current_user().user_id:
        flash("You cannot delete your own account.", "danger")
    elif account_has_history(user.user_id):
        flash("This account has history (attempts, courses, quizzes or audit records) and cannot be "
              "deleted. Deactivate it instead.", "danger")
    else:
        email = user.email
        db.session.delete(user)
        log_audit("ACCOUNT_DELETED", "USER", user_id, {"email": email}, commit=False)
        db.session.commit()
        flash("Account deleted.", "success")
    return _back()


@bp.route("/quizzes")
@roles_required("ADMIN")
def quizzes():
    rows = Quiz.query.order_by(Quiz.created_at.desc()).all()
    owner_ids = {q.instructor_id for q in rows}
    owners = {u.user_id: u.full_name for u in User.query.filter(User.user_id.in_(owner_ids))} if owner_ids else {}
    instructors = User.query.filter_by(role="INSTRUCTOR", account_status="ACTIVE").order_by(User.full_name).all()
    return render_template("admin_quizzes.html", quizzes=rows, owners=owners, instructors=instructors)


@bp.route("/quizzes/<int:quiz_id>/reassign", methods=["POST"])
@roles_required("ADMIN")
def reassign_quiz(quiz_id):
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        abort(404)
    new_id = request.form.get("instructor_id", type=int)
    target = db.session.get(User, new_id) if new_id else None
    if target is None or target.role != "INSTRUCTOR" or target.account_status != "ACTIVE":
        flash("Please choose an active instructor.", "danger")
    elif target.user_id == quiz.instructor_id:
        flash("This instructor is already responsible for the quiz.", "warning")
    else:
        old_id = quiz.instructor_id
        quiz.instructor_id = target.user_id
        log_audit("QUIZ_REASSIGNED", "QUIZ", quiz.quiz_id, {"from": old_id, "to": target.user_id}, commit=False)
        db.session.commit()
        flash("Quiz reassigned.", "success")
    return redirect(url_for("admin.quizzes"))
