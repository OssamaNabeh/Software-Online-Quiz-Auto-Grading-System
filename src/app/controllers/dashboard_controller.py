"""Role home pages (FR-02) and the student's available-quizzes dashboard (FR-10)."""
from flask import Blueprint, redirect, render_template, request, url_for

from ..models.availability import quiz_status_for
from ..repositories import AuditRepository, CourseRepository, QuizRepository, UserRepository
from ..utils.clock import now
from ..utils.security import current_user, home_endpoint_for, login_required, roles_required

bp = Blueprint("dashboard", __name__)
course_repo = CourseRepository()
quiz_repo = QuizRepository()
user_repo = UserRepository()
audit_repo = AuditRepository()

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
    course_ids = course_repo.get_enrolled_course_ids(student.user_id)
    quizzes = quiz_repo.list_published_for_courses(course_ids)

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
    courses = course_repo.list_by_instructor(instructor.user_id)
    quizzes = quiz_repo.list_by_instructor(instructor.user_id)
    return render_template("instructor_dashboard.html", courses=courses, quizzes=quizzes)


@bp.route("/admin/dashboard")
@roles_required("ADMIN")
def admin_dashboard():
    stats = {
        "users": user_repo.count_all(),
        "students": user_repo.count_by_role("STUDENT"),
        "instructors": user_repo.count_by_role("INSTRUCTOR"),
        "courses": course_repo.count_all(),
    }
    audit = audit_repo.list_recent(limit=15)
    return render_template("admin_dashboard.html", stats=stats, audit=audit)


@bp.route("/admin/audit")
@roles_required("ADMIN")
def audit_log():
    """FR-02: administrators have audit functions."""
    action = (request.args.get("action") or "").strip()
    rows = audit_repo.list_by_action(action or None, limit=200)
    return render_template("admin_audit.html", rows=rows, action=action)


@bp.route("/faq")
def faq():
    """SRS 2.7: FAQ page with short in-app help per role (public page)."""
    return render_template("faq.html")
