"""StudentResultsController (Person A, Phase 5) - FR-20 / UC-24: a student views ONLY their own
results, and only while a release covers them (Rule D). Read-only: nothing is ever changed here.
(Release/Hide, FR-19, belongs to Person C's ResultController.)"""
from flask import Blueprint, abort, render_template

from ..extensions import db
from ..models.attempt import QuizAttempt
from ..models.quiz import Quiz
from ..models.results import attempt_feedback, released_results
from ..utils.security import current_user, ensure_owner, roles_required

bp = Blueprint("student_results", __name__)


@bp.route("/student/quizzes/<int:quiz_id>/results")
@roles_required("STUDENT")
def quiz_results(quiz_id):
    student = current_user()
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        abort(404)
    has_attempt = QuizAttempt.query.filter_by(quiz_id=quiz_id, student_id=student.user_id).first() is not None
    if not has_attempt and not quiz.course.is_enrolled(student.user_id):
        abort(404)  # do not reveal quizzes of courses the student is not in
    data = released_results(quiz, student.user_id)
    return render_template("student_results.html", quiz=quiz, data=data)


@bp.route("/student/results/attempts/<int:attempt_id>")
@roles_required("STUDENT")
def attempt_detail(attempt_id):
    student = current_user()
    attempt = db.session.get(QuizAttempt, attempt_id)
    if attempt is None:
        abort(404)
    ensure_owner(attempt.student_id)            # someone else's attempt -> 403 + audit record
    quiz = db.session.get(Quiz, attempt.quiz_id)
    data = released_results(quiz, student.user_id)
    row = next((r for r in data.rows if r.attempt.attempt_id == attempt_id), None)
    if row is None:
        abort(404)                              # own attempt, but no release covers it
    items = attempt_feedback(attempt) if data.show_feedback else None
    return render_template("student_attempt_results.html", quiz=quiz, row=row, items=items)
