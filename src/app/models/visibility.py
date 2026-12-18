"""ResultVisibilitySetting model (FR-19 — Person C).

Provides `ResultVisibilitySetting.is_released(grade)` used by Person A (FR-20)
and visibility helpers used by Person B's instructor results page (FR-18/FR-19).
"""
from __future__ import annotations

from sqlalchemy import or_

from ..extensions import db
from ..utils.clock import now


class ResultVisibilitySetting(db.Model):
    __tablename__ = "result_visibility_settings"
    setting_id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.quiz_id"), nullable=False)
    instructor_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=True)
    state = db.Column(db.Enum("HIDDEN", "RELEASED", name="visibility_state"), nullable=False)
    released_at = db.Column(db.DateTime, nullable=False, default=now)
    covers_grades_finalized_through = db.Column(db.DateTime, nullable=False, default=now)
    show_answer_feedback = db.Column(db.Boolean, nullable=False, default=False)

    @classmethod
    def effective_setting(cls, quiz_id: int, student_id: int) -> "ResultVisibilitySetting | None":
        """Return the most recent visibility setting applicable to (quiz_id, student_id)."""
        return (
            cls.query.filter(
                cls.quiz_id == quiz_id,
                or_(cls.student_id == student_id, cls.student_id.is_(None)),
            )
            .order_by(cls.released_at.desc(), cls.setting_id.desc())
            .first()
        )

    @classmethod
    def is_released(cls, grade) -> bool:
        """FR-19: Return True iff `grade` is currently covered by a RELEASED setting.

        Rules enforced:
        - Grades are hidden by default (no setting -> False).
        - Latest applicable setting (student-specific or quiz-wide) wins.
        - A release only covers grades finalized at or before `covers_grades_finalized_through`,
          so a later extra attempt remains hidden until a new release covers it.
        """
        if grade is None:
            return False

        from .attempt import QuizAttempt

        attempt = db.session.get(QuizAttempt, grade.attempt_id)
        if attempt is None:
            return False

        setting = cls.effective_setting(attempt.quiz_id, attempt.student_id)
        if setting is None or setting.state != "RELEASED":
            return False

        return grade.finalized_at <= setting.covers_grades_finalized_through

    @classmethod
    def shows_answer_feedback(cls, grade) -> bool:
        """Return True iff `grade` is released AND its governing release enabled answer feedback."""
        if not cls.is_released(grade):
            return False

        from .attempt import QuizAttempt

        attempt = db.session.get(QuizAttempt, grade.attempt_id)
        if attempt is None:
            return False

        setting = cls.effective_setting(attempt.quiz_id, attempt.student_id)
        return bool(setting and setting.show_answer_feedback)
