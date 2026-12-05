
from datetime import datetime
from src.app.extensions import db


class Quiz(db.Model):

    __tablename__ = "quizzes"

    quiz_id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    course_id = db.Column(
        db.Integer,
        db.ForeignKey("courses.course_id"),
        nullable=False
    )

    instructor_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id"),
        nullable=False
    )

    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)

    duration_minutes = db.Column(db.SmallInteger, nullable=False)
    opens_at = db.Column(db.DateTime, nullable=False)
    closes_at = db.Column(db.DateTime, nullable=False)

    status = db.Column(
        db.Enum("DRAFT", "PUBLISHED", name="quiz_status"),
        nullable=False,
        default="DRAFT"
    )

    shuffle_questions = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    grade_policy = db.Column(
        db.Enum("FIRST", "LATEST", "BEST", name="grade_policy"),
        nullable=False,
        default="FIRST"
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow
    )

    quiz_questions = db.relationship(
        "QuizQuestion",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.position"
    )

    def validate(self):

        if not self.title or not self.title.strip():
            raise ValueError("Quiz title is required")

        if not 1 <= self.duration_minutes <= 300:
            raise ValueError("Duration must be between 1 and 300 minutes")

        if self.opens_at >= self.closes_at:
            raise ValueError("Closing time must be after opening time")

        total_window = (self.closes_at - self.opens_at).total_seconds() / 60

        if total_window < self.duration_minutes:
            raise ValueError("Quiz window must be at least as long as its duration")

        if self.grade_policy not in ["FIRST", "LATEST", "BEST"]:
            raise ValueError("Invalid grade policy")

        return True

    def publish(self):

        self.validate()

        if not self.quiz_questions:
            raise ValueError("A quiz must contain at least one question")

        self.status = "PUBLISHED"

    def unpublish(self):
        self.status = "DRAFT"

    def add_question(self, question, position, points_override=None):

        if self.status == "PUBLISHED":
            raise ValueError("Unpublish the quiz before editing its questions")

        if question.status != "ACTIVE":
            raise ValueError("Archived questions cannot be added")

        if any(q.question_id == question.question_id for q in self.quiz_questions):
            raise ValueError("Question already exists in this quiz")

        quiz_question = QuizQuestion(
            question=question,
            position=position,
            points_override=points_override
        )

        self.quiz_questions.append(quiz_question)

        return quiz_question
