"""Attempt-side models. Table structure is FIXED by the Phase 3 data dictionary.
Person C extends these (eligibility transaction, autosave, grading...).
Person A only READS QuizAttempt/AttemptAuthorization for the FR-10 dashboard status."""
from ..extensions import db
from ..utils.clock import now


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
