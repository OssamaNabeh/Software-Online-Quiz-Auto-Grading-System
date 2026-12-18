"""Quiz-content models. Table structure is FIXED by the Phase 3 data dictionary.
Person B extends these classes with their methods (validation, locking, publish rules...).
Person A only uses Quiz for the student dashboard (FR-10)."""
from ..extensions import db
from ..utils.clock import now
from datetime import timedelta

class QuestionBank(db.Model):
    __tablename__ = "question_banks"
    bank_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    topic = db.Column(db.String(100), nullable=True)
    instructor_id = db.Column(db.Integer, db.ForeignKey("users.user_id"), nullable=False)
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    questions = db.relationship(
        "Question",
        backref="bank",
        lazy=True
    )

    def validate(self):
        if not self.name or not self.name.strip():
            raise ValueError("Bank name cannot be empty")
        
    def archive(self):
        self.is_archived = True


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

    def validate(self):
        if not self.text or not self.text.strip():
            raise ValueError("Question text cannot be empty")

        if self.type not in [
            "SINGLE_CHOICE",
            "MULTIPLE_SELECT",
            "TRUE_FALSE"
        ]:
            raise ValueError("Invalid question type")

        if not isinstance(self.options, list) or len(self.options) < 2:
            raise ValueError("At least two options are required")

        if not isinstance(self.correct_answer, list):
            raise ValueError("Correct answer must be a list")

        if not self.correct_answer:
            raise ValueError("Correct answer is required")

        if not all(answer in self.options for answer in self.correct_answer):
            raise ValueError("Correct answer must be one of the options")

        if self.type == "SINGLE_CHOICE" and len(self.correct_answer) != 1:
            raise ValueError("Only one correct answer is allowed")

        if self.type == "TRUE_FALSE":
            if self.options != ["True", "False"]:
                raise ValueError("True/False options must be True and False")

        if self.points is None or float(self.points) <= 0:
            raise ValueError("Points must be positive")

    def edit(self, **changes):
        if self.is_locked:
            new_question = Question(
                bank_id=self.bank_id,
                copied_from_id=self.question_id,
                text=self.text,
                type=self.type,
                options=self.options,
                correct_answer=self.correct_answer,
                points=self.points,
                difficulty=self.difficulty,
                topic=self.topic
            )

            db.session.add(new_question)
            db.session.flush()

            for key, value in changes.items():
                setattr(new_question, key, value)

            new_question.validate()

            return new_question

        for key, value in changes.items():
            setattr(self, key, value)

        self.validate()

        return self

    def archive(self):
        self.status = "ARCHIVED"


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
    quiz_questions = db.relationship(
        "QuizQuestion",
        backref="quiz",
        lazy=True,
        order_by="QuizQuestion.position"
    )

    def validate(self):
        if not self.title or not self.title.strip():
            raise ValueError("Quiz title cannot be empty")

        if not isinstance(self.duration_minutes, int):
            raise ValueError("Duration must be a number")

        if not 1 <= self.duration_minutes <= 300:
            raise ValueError("Duration must be between 1 and 300 minutes")

        if not self.opens_at or not self.closes_at:
            raise ValueError("Quiz dates are required")

        if self.opens_at >= self.closes_at:
            raise ValueError("Opening date must be before closing date")

        if self.grade_policy not in ["FIRST", "LATEST", "BEST"]:
            raise ValueError("Invalid grade policy")
        
        if self.opens_at >= self.closes_at:
            raise ValueError("Opening date must be before closing date")
        
        if self.closes_at - self.opens_at < timedelta(minutes=self.duration_minutes):
            raise ValueError("Quiz availability window must be at least the quiz duration")
        

    def add_question(self, question, position, points_override=None):
        if question.status != "ACTIVE":
            raise ValueError("Question is not active")

        existing = QuizQuestion.query.filter_by(
            quiz_id=self.quiz_id,
            question_id=question.question_id
        ).first()

        if existing:
            raise ValueError("Question already exists in quiz")

        if points_override is not None and float(points_override) <= 0:
            raise ValueError("Points must be positive")

        item = QuizQuestion(
            quiz_id=self.quiz_id,
            question_id=question.question_id,
            position=position,
            points_override=points_override
        )

        db.session.add(item)

        return item

    def publish(self):
        self.validate()

        if not self.quiz_questions:
            raise ValueError("Quiz must contain at least one question")

        self.status = "PUBLISHED"

        for item in self.quiz_questions:
            item.question.is_locked = True

    def unpublish(self):
        if self.status != "PUBLISHED":
            raise ValueError("Quiz is not published")

        self.status = "DRAFT"


class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"
    quiz_question_id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.quiz_id"), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey("questions.question_id"), nullable=False)
    position = db.Column(db.SmallInteger, nullable=False)
    points_override = db.Column(db.Numeric(6, 2), nullable=True)
    question = db.relationship("Question")
