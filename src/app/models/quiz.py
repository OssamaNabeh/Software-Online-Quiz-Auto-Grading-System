"""Quiz-content models. Table structure is FIXED by the Phase 3 data dictionary.
Person B extends these classes with their methods (validation, locking, publish rules...).
Person A only uses Quiz for the student dashboard (FR-10)."""
from ..extensions import db
from ..utils.clock import now


class QuestionBank(db.Model):
    __tablename__ = "question_banks"
    bank_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    topic = db.Column(db.String(100), nullable=True)
    instructor_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class Question(db.Model):
    __tablename__ = "questions"
    question_id = db.Column(db.Integer, primary_key=True)
    bank_id = db.Column(db.Integer, db.ForeignKey("question_banks.bank_id"), nullable=False)
    copied_from_id = db.Column(db.Integer, db.ForeignKey("questions.question_id"), nullable=True)
    text = db.Column(db.Text, nullable=False)
    type = db.Column(db.Enum("SINGLE_CHOICE", "MULTIPLE_SELECT", "TRUE_FALSE", name="question_type"), nullable=False)
    options = db.Column(db.JSON, nullable=False)
    correct_answer = db.Column(db.JSON, nullable=False)
    points = db.Column(db.Numeric(6, 2), nullable=False, default=1)
    difficulty = db.Column(db.Enum("EASY", "MEDIUM", "HARD", name="difficulty"), nullable=False, default="MEDIUM")
    topic = db.Column(db.String(100), nullable=True)
    status = db.Column(db.Enum("ACTIVE", "ARCHIVED", name="question_status"), nullable=False, default="ACTIVE")
    is_locked = db.Column(db.Boolean, nullable=False, default=False)


class Quiz(db.Model):
    __tablename__ = "quizzes"
    __table_args__ = (
        db.CheckConstraint("duration_minutes BETWEEN 1 AND 300", name="ck_quiz_duration"),
        db.CheckConstraint("opens_at < closes_at", name="ck_quiz_window"),
    )
    quiz_id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.course_id"), nullable=False)
    instructor_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    duration_minutes = db.Column(db.SmallInteger, nullable=False)
    opens_at = db.Column(db.DateTime, nullable=False)
    closes_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.Enum("DRAFT", "PUBLISHED", name="quiz_status"), nullable=False, default="DRAFT")
    shuffle_questions = db.Column(db.Boolean, nullable=False, default=False)
    grade_policy = db.Column(db.Enum("FIRST", "LATEST", "BEST", name="grade_policy"), nullable=False, default="FIRST")
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    course = db.relationship("Course", foreign_keys=[course_id])


class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"
    quiz_question_id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.quiz_id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.question_id"), nullable=False)
    position = db.Column(db.SmallInteger, nullable=False)
    points_override = db.Column(db.Numeric(6, 2), nullable=True)
