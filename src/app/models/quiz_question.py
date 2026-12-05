
from src.app.extensions import db


class QuizQuestion(db.Model):

    __tablename__ = "quiz_questions"

    quiz_question_id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    quiz_id = db.Column(
        db.Integer,
        db.ForeignKey("quizzes.quiz_id"),
        nullable=False
    )

    question_id = db.Column(
        db.Integer,
        db.ForeignKey("questions.question_id"),
        nullable=False
    )

    position = db.Column(db.SmallInteger, nullable=False)

    points_override = db.Column(db.Numeric(6, 2), nullable=True)

    quiz = db.relationship(
        "Quiz",
        back_populates="quiz_questions"
    )

    question = db.relationship(
        "Question",
        back_populates="quiz_questions"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "quiz_id",
            "position",
            name="unique_quiz_question_position"
        ),
        db.UniqueConstraint(
            "quiz_id",
            "question_id",
            name="unique_question_per_quiz"
        ),
    )

    def validate(self):

        if self.position is None or not 1 <= self.position <= 32767:
            raise ValueError("Invalid question position")

        if self.points_override is not None and self.points_override <= 0:
            raise ValueError("Points override must be greater than zero")

        return True
