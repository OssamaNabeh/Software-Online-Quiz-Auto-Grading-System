"""Attempt-side models. Table structure is FIXED by the Phase 3 data dictionary.
Person C extends these (eligibility transaction, autosave, grading, FR-16/17).
Person A only READS QuizAttempt/AttemptAuthorization for the FR-10 dashboard status."""
from __future__ import annotations

from sqlalchemy import event, inspect, select

from ..extensions import db
from ..utils.clock import now

FINAL_ATTEMPT_STATES = ("SUBMITTED", "AUTO_SUBMITTED")


class ImmutableRecordError(ValueError):
    """Raised when application code attempts to update or delete a finalized record (FR-17)."""


class AttemptAuthorization(db.Model):
    __tablename__ = "attempt_authorizations"
    authorization_id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.quiz_id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    instructor_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    granted_at = db.Column(db.DateTime, nullable=False, default=now)
    expires_at = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.Enum("UNUSED", "USED", "REVOKED", name="auth_status"), nullable=False, default="UNUSED")
    consumed_at = db.Column(db.DateTime, nullable=True)


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"
    __table_args__ = (
        db.UniqueConstraint("student_id", "quiz_id", "attempt_number", name="uq_attempt_number"),
    )
    attempt_id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.quiz_id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    authorization_id = db.Column(db.Integer, db.ForeignKey("attempt_authorizations.authorization_id"),
                                 unique=True, nullable=True)
    attempt_number = db.Column(db.SmallInteger, nullable=False)
    started_at = db.Column(db.DateTime, nullable=False, default=now)
    deadline_at = db.Column(db.DateTime, nullable=False)
    submitted_at = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.Enum("IN_PROGRESS", "SUBMITTED", "AUTO_SUBMITTED", name="attempt_status"),
                       nullable=False, default="IN_PROGRESS")

    grade = db.relationship("Grade", uselist=False, backref="attempt")


class Answer(db.Model):
    __tablename__ = "answers"
    __table_args__ = (db.UniqueConstraint("attempt_id", "quiz_question_id", name="uq_answer"),)
    answer_id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.attempt_id"), nullable=False)
    quiz_question_id = db.Column(db.Integer, db.ForeignKey("quiz_questions.quiz_question_id"), nullable=False)
    selected_options = db.Column(db.JSON, nullable=False)
    saved_at = db.Column(db.DateTime, nullable=False, default=now)
    is_correct = db.Column(db.Boolean, nullable=True)
    awarded_points = db.Column(db.Numeric(6, 2), nullable=True)


class Grade(db.Model):
    __tablename__ = "grades"
    grade_id = db.Column(db.Integer, primary_key=True)
    attempt_id = db.Column(db.Integer, db.ForeignKey("quiz_attempts.attempt_id"), unique=True, nullable=False)
    total_score = db.Column(db.Numeric(7, 2), nullable=False)
    max_score = db.Column(db.Numeric(7, 2), nullable=False)
    percentage = db.Column(db.Numeric(5, 2), nullable=False)
    finalized_at = db.Column(db.DateTime, nullable=False, default=now)

    @classmethod
    def first_grade(cls, quiz_id: int, student_id: int) -> "Grade | None":
        return first_grade(quiz_id, student_id)

    @classmethod
    def latest_grade(cls, quiz_id: int, student_id: int) -> "Grade | None":
        return latest_grade(quiz_id, student_id)

    @classmethod
    def best_grade(cls, quiz_id: int, student_id: int) -> "Grade | None":
        return best_grade(quiz_id, student_id)

    @classmethod
    def official_grade(cls, quiz_or_id, student_id: int) -> "Grade | None":
        return official_grade(quiz_or_id, student_id)


# ---------------------------------------------------------------------------
# FR-17: Derived grade queries (never overwrite or mutate earlier grades)
# Used by Person B (FR-18, FR-21) and Person A (FR-20).
# ---------------------------------------------------------------------------

def _finalized_grades_query(quiz_id: int, student_id: int):
    return (
        db.session.query(Grade)
        .join(QuizAttempt, Grade.attempt_id == QuizAttempt.attempt_id)
        .filter(
            QuizAttempt.quiz_id == quiz_id,
            QuizAttempt.student_id == student_id,
            QuizAttempt.status.in_(FINAL_ATTEMPT_STATES),
        )
    )


def first_grade(quiz_id: int, student_id: int) -> Grade | None:
    """Return the Grade of the student's earliest finalized attempt for this quiz."""
    return (
        _finalized_grades_query(quiz_id, student_id)
        .order_by(QuizAttempt.attempt_number.asc())
        .first()
    )


def latest_grade(quiz_id: int, student_id: int) -> Grade | None:
    """Return the Grade of the student's most recent finalized attempt for this quiz."""
    return (
        _finalized_grades_query(quiz_id, student_id)
        .order_by(QuizAttempt.attempt_number.desc())
        .first()
    )


def best_grade(quiz_id: int, student_id: int) -> Grade | None:
    """Return the highest-scoring finalized Grade (earliest attempt breaks ties)."""
    return (
        _finalized_grades_query(quiz_id, student_id)
        .order_by(Grade.total_score.desc(), QuizAttempt.attempt_number.asc())
        .first()
    )


def official_grade(quiz_or_id, student_id: int) -> Grade | None:
    """Derive the official Grade according to Quiz.grade_policy (FIRST / LATEST / BEST)."""
    from .quiz import Quiz

    if isinstance(quiz_or_id, int):
        quiz = db.session.get(Quiz, quiz_or_id)
    else:
        quiz = quiz_or_id
    if quiz is None:
        return None

    policy = getattr(quiz, "grade_policy", "FIRST") or "FIRST"
    if policy == "LATEST":
        return latest_grade(quiz.quiz_id, student_id)
    if policy == "BEST":
        return best_grade(quiz.quiz_id, student_id)
    return first_grade(quiz.quiz_id, student_id)


def attempt_history(quiz_id: int, student_id: int) -> list[QuizAttempt]:
    """Return all attempts for (quiz_id, student_id) ordered by attempt_number ascending."""
    return (
        QuizAttempt.query.filter_by(quiz_id=quiz_id, student_id=student_id)
        .order_by(QuizAttempt.attempt_number.asc())
        .all()
    )


# ---------------------------------------------------------------------------
# FR-17 & FR-16: ORM Immutability Listeners ("finalized rows cannot be
# updated or deleted by the application"; authorizations cannot be deleted).
# ---------------------------------------------------------------------------

@event.listens_for(Grade, "before_update")
def _prevent_grade_update(_mapper, _connection, _target):
    raise ImmutableRecordError("Finalized grades are immutable and cannot be updated.")


@event.listens_for(Grade, "before_delete")
def _prevent_grade_delete(_mapper, _connection, _target):
    raise ImmutableRecordError("Finalized grades are immutable and cannot be deleted.")


@event.listens_for(QuizAttempt, "before_update")
def _prevent_finalized_attempt_update(_mapper, _connection, target):
    status_hist = inspect(target).attrs.status.history
    previous_status = status_hist.deleted[0] if status_hist.deleted else target.status
    if previous_status in FINAL_ATTEMPT_STATES:
        raise ImmutableRecordError("Finalized quiz attempts cannot be updated.")


@event.listens_for(QuizAttempt, "before_delete")
def _prevent_finalized_attempt_delete(_mapper, _connection, target):
    if target.status in FINAL_ATTEMPT_STATES:
        raise ImmutableRecordError("Finalized quiz attempts cannot be deleted.")


@event.listens_for(Answer, "before_update")
def _prevent_finalized_answer_update(_mapper, connection, target):
    # Once a Grade exists for the attempt, answers are completely frozen.
    graded = connection.execute(
        select(Grade.grade_id).where(Grade.attempt_id == target.attempt_id)
    ).first()
    if graded is not None:
        raise ImmutableRecordError("Answers for a graded attempt cannot be updated.")

    # Even during grading (before Grade row insert), selected_options cannot be altered
    # once the attempt is finalized.
    if inspect(target).attrs.selected_options.history.has_changes():
        row = connection.execute(
            select(QuizAttempt.status).where(QuizAttempt.attempt_id == target.attempt_id)
        ).first()
        if row is not None and row[0] in FINAL_ATTEMPT_STATES:
            raise ImmutableRecordError("Selected answers of a finalized attempt cannot be updated.")


@event.listens_for(Answer, "before_delete")
def _prevent_finalized_answer_delete(_mapper, connection, target):
    row = connection.execute(
        select(QuizAttempt.status).where(QuizAttempt.attempt_id == target.attempt_id)
    ).first()
    if row is not None and row[0] in FINAL_ATTEMPT_STATES:
        raise ImmutableRecordError("Answers of a finalized attempt cannot be deleted.")


@event.listens_for(AttemptAuthorization, "before_delete")
def _prevent_authorization_delete(_mapper, _connection, _target):
    raise ImmutableRecordError(
        "Attempt authorizations cannot be deleted; revoke unused authorizations instead."
    )
