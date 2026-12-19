"""CourseController (Person A) - FR-04: courses and enrollment.
Admin: create courses and assign an instructor.
Instructor (owner of the course): enroll / remove students, singly or from a list of IDs."""
import re

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from ..models.course import Course
from ..repositories import CourseRepository, UserRepository
from ..utils.security import current_user, ensure_owner, log_audit, roles_required

bp = Blueprint("courses", __name__, url_prefix="/courses")
course_repo = CourseRepository()
user_repo = UserRepository()


@bp.route("/")
@roles_required("ADMIN", "INSTRUCTOR")
def list_courses():
    user = current_user()
    if user.role == "INSTRUCTOR":
        courses = course_repo.list_by_instructor(user.user_id)
    else:
        courses = course_repo.list_all_ordered()
    return render_template("courses/list.html", courses=courses)


@bp.route("/new", methods=["GET", "POST"])
@roles_required("ADMIN")
def create_course():
    instructors = user_repo.list_active_instructors()
    if request.method == "POST":
        code = (request.form.get("code") or "").strip().upper()
        title = (request.form.get("title") or "").strip()
        term = (request.form.get("term") or "").strip()
        instructor_id = request.form.get("instructor_id", type=int)
        error = None
        if not code or len(code) > 20 or not title or len(title) > 150 or not term or len(term) > 30:
            error = "Code, title and term are required (code up to 20, title up to 150, term up to 30 characters)."
        elif not any(i.user_id == instructor_id for i in instructors):
            error = "Please choose a valid instructor."
        elif course_repo.get_by_code_and_term(code, term):
            error = "A course with this code already exists in this term."
        if error:
            flash(error, "danger")
            return render_template("courses/form.html", instructors=instructors, form=request.form), 400
        course = Course(code=code, title=title, term=term, instructor_id=instructor_id)
        course_repo.add(course)
        course_repo.flush()
        log_audit("COURSE_CREATED", "COURSE", course.course_id,
                  {"code": code, "term": term, "instructor_id": instructor_id}, commit=False)
        course_repo.commit()
        flash(f"Course {code} created.", "success")
        return redirect(url_for("courses.list_courses"))
    return render_template("courses/form.html", instructors=instructors, form={})


def _owned_course_or_404(course_id):
    course = course_repo.get_by_id(course_id)
    if course is None:
        abort(404)
    ensure_owner(course.instructor_id)  # FR-02: only the course's instructor
    return course


@bp.route("/<int:course_id>/enrollments")
@roles_required("INSTRUCTOR")
def enrollments(course_id):
    course = _owned_course_or_404(course_id)
    return render_template("courses/enrollments.html", course=course, students=course.enrolled_students())


@bp.route("/<int:course_id>/enroll", methods=["POST"])
@roles_required("INSTRUCTOR")
def enroll(course_id):
    course = _owned_course_or_404(course_id)
    raw = request.form.get("university_ids") or ""
    ids = [p for p in re.split(r"[\s,;]+", raw) if p]
    if not ids:
        flash("Enter at least one student university ID.", "danger")
        return redirect(url_for("courses.enrollments", course_id=course_id))
    result = course.enroll_by_university_ids(ids)
    log_audit("STUDENTS_ENROLLED", "COURSE", course.course_id,
              {"enrolled": result["enrolled"], "unknown": result["unknown"]}, commit=False)
    course_repo.commit()
    if result["enrolled"]:
        flash(f"Enrolled {len(result['enrolled'])} student(s).", "success")
    if result["already"]:
        flash("Already enrolled (skipped): " + ", ".join(result["already"]), "warning")
    if result["unknown"]:
        flash("Unknown IDs (skipped): " + ", ".join(result["unknown"]), "warning")
    return redirect(url_for("courses.enrollments", course_id=course_id))


@bp.route("/<int:course_id>/unenroll/<int:student_id>", methods=["POST"])
@roles_required("INSTRUCTOR")
def unenroll(course_id, student_id):
    course = _owned_course_or_404(course_id)
    if course.remove_student(student_id):
        log_audit("STUDENT_REMOVED", "COURSE", course.course_id, {"student_id": student_id}, commit=False)
        course_repo.commit()
        flash("Student removed from the course. Their attempts are kept.", "success")
    else:
        flash("This student is not enrolled in the course.", "warning")
    return redirect(url_for("courses.enrollments", course_id=course_id))
