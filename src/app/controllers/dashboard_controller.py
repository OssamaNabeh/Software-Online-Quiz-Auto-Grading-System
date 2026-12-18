"""Role home pages (FR-02) and the student's available-quizzes dashboard (FR-10)."""
from flask import Blueprint, redirect, render_template, request, url_for

from ..models.audit import AuditRecord
from ..models.availability import quiz_status_for
from ..models.course import Course, Enrollment
from ..models.quiz import Quiz
from ..models.user import User
from ..utils.clock import now
from ..utils.security import current_user, home_endpoint_for, login_required, roles_required

bp = Blueprint("dashboard", __name__)

STATUS_FILTERS = ["All", "Upcoming", "Available", "In progress", "Completed"]


@bp.route("/")
def index():
    user = current_user()
    if user is None:
        return redirect(url_for("auth.login"))
    return redirect(url_for(home_endpoint_for(user)))


@bp.route("/student/dashboard")
@roles_required("STUDENT")
def student_dashboard():
    """FR-10: only the student's OWN enrolled courses' published quizzes, with server-computed status."""
    student = current_user()
    at = now()
    course_ids = [e.course_id for e in Enrollment.query.filter_by(student_id=student.user_id)]
    quizzes = []
    if course_ids:
        quizzes = (Quiz.query.filter(Quiz.course_id.in_(course_ids), Quiz.status == "PUBLISHED")
                   .order_by(Quiz.opens_at).all())

    rows = []
    for quiz in quizzes:
        status = quiz_status_for(quiz, student.user_id, at)
        rows.append({"quiz": quiz, "status": status})

    chosen = request.args.get("status", "All")
    if chosen not in STATUS_FILTERS:
        chosen = "All"
    visible = rows if chosen == "All" else [r for r in rows if r["status"].label == chosen]
    # Closed quizzes with no attempt are listed only under "All"
    return render_template("student_dashboard.html", rows=visible, filters=STATUS_FILTERS,
                           chosen=chosen, total=len(rows))


@bp.route("/instructor/dashboard")
@roles_required("INSTRUCTOR")
def instructor_dashboard():
    instructor = current_user()
    courses = Course.query.filter_by(instructor_id=instructor.user_id).order_by(Course.code).all()
    quizzes = Quiz.query.filter_by(instructor_id=instructor.user_id).order_by(Quiz.created_at.desc()).all()
    return render_template("instructor_dashboard.html", courses=courses, quizzes=quizzes)


@bp.route("/admin/dashboard")
@roles_required("ADMIN")
def admin_dashboard():
    stats = {
        "users": User.query.count(),
        "students": User.query.filter_by(role="STUDENT").count(),
        "instructors": User.query.filter_by(role="INSTRUCTOR").count(),
        "courses": Course.query.count(),
    }
    audit = AuditRecord.query.order_by(AuditRecord.audit_id.desc()).limit(15).all()
    return render_template("admin_dashboard.html", stats=stats, audit=audit)


@bp.route("/admin/audit")
@roles_required("ADMIN")
def audit_log():
    """FR-02: administrators have audit functions."""
    action = (request.args.get("action") or "").strip()
    query = AuditRecord.query
    if action:
        query = query.filter(AuditRecord.action == action)
    rows = query.order_by(AuditRecord.audit_id.desc()).limit(200).all()
    return render_template("admin_audit.html", rows=rows, action=action)


@bp.route("/faq")
def faq():
    """SRS 2.7: FAQ page with short in-app help per role (public page)."""
    return render_template("faq.html")
