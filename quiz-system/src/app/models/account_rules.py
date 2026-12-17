"""FR-03 account rules used by the administrator functions (Model layer, no Flask).
Accounts with history are deactivated, never deleted (SRS FR-03 / UC-05 extension 2a)."""
from sqlalchemy import or_

from ..extensions import db
from .attempt import AttemptAuthorization, QuizAttempt
from .audit import AuditRecord
from .course import Course, Enrollment
from .quiz import QuestionBank, Quiz
from .visibility import ResultVisibilitySetting


def _exists(query) -> bool:
    return query.first() is not None


def has_attempts(user_id: int) -> bool:
    return _exists(db.session.query(QuizAttempt.attempt_id).filter(QuizAttempt.student_id == user_id))


def owns_content(user_id: int) -> bool:
    """Courses, quizzes or question banks the instructor is responsible for."""
    return (
        _exists(db.session.query(Course.course_id).filter(Course.instructor_id == user_id))
        or _exists(db.session.query(Quiz.quiz_id).filter(Quiz.instructor_id == user_id))
        or _exists(db.session.query(QuestionBank.bank_id).filter(QuestionBank.instructor_id == user_id))
    )


def account_has_history(user_id: int) -> bool:
    """True if ANY record refers to this account: such an account may only be deactivated."""
    return (
        has_attempts(user_id)
        or owns_content(user_id)
        or _exists(db.session.query(AuditRecord.audit_id).filter(AuditRecord.actor_id == user_id))
        or _exists(db.session.query(Enrollment.course_id).filter(Enrollment.student_id == user_id))
        or _exists(db.session.query(AttemptAuthorization.authorization_id).filter(
            or_(AttemptAuthorization.student_id == user_id, AttemptAuthorization.instructor_id == user_id)))
        or _exists(db.session.query(ResultVisibilitySetting.setting_id).filter(
            or_(ResultVisibilitySetting.student_id == user_id, ResultVisibilitySetting.instructor_id == user_id)))
    )


def role_change_blockers(user, new_role: str):
    """Return the reason a role change is refused, or None if it is allowed."""
    if new_role == user.role:
        return "The account already has this role."
    if user.role == "STUDENT" and (has_attempts(user.user_id) or _exists(
            db.session.query(Enrollment.course_id).filter(Enrollment.student_id == user.user_id))):
        return "This student has enrollments or attempts, so the role cannot change. Deactivate the account instead."
    if user.role == "INSTRUCTOR" and owns_content(user.user_id):
        return "This instructor owns courses, quizzes or question banks. Reassign them first."
    return None
