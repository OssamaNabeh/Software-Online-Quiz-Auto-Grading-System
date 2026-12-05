
from src.app.extensions import db


class Question(db.Model):

    __tablename__ = "questions"

    question_id = db.Column(db.Integer, primary_key=True, autoincrement=True)

    bank_id = db.Column(
        db.Integer,
        db.ForeignKey("question_banks.bank_id"),
        nullable=False
    )

    copied_from_id = db.Column(
        db.Integer,
        db.ForeignKey("questions.question_id"),
        nullable=True
    )

    text = db.Column(db.Text, nullable=False)

    type = db.Column(
        db.Enum(
            "SINGLE_CHOICE",
            "MULTIPLE_SELECT",
            "TRUE_FALSE",
            name="question_type"
        ),
        nullable=False
    )

    options = db.Column(db.JSON, nullable=False)
    correct_answer = db.Column(db.JSON, nullable=False)

    points = db.Column(db.Numeric(6, 2), nullable=False, default=1)

    difficulty = db.Column(
        db.Enum("EASY", "MEDIUM", "HARD", name="question_difficulty"),
        nullable=False,
        default="MEDIUM"
    )

    topic = db.Column(db.String(100), nullable=True)

    status = db.Column(
        db.Enum("ACTIVE", "ARCHIVED", name="question_status"),
        nullable=False,
        default="ACTIVE"
    )

    is_locked = db.Column(db.Boolean, nullable=False, default=False)

    bank = db.relationship("QuestionBank", back_populates="questions")

    copied_from = db.relationship(
        "Question",
        remote_side=[question_id],
        foreign_keys=[copied_from_id]
    )

    quiz_questions = db.relationship(
        "QuizQuestion",
        back_populates="question"
    )

    def validate(self):

        if not self.text or not self.text.strip():
            raise ValueError("Question text cannot be empty")

        if self.type not in ["SINGLE_CHOICE", "MULTIPLE_SELECT", "TRUE_FALSE"]:
            raise ValueError("Invalid question type")

        if not isinstance(self.options, list) or len(self.options) < 2:
            raise ValueError("At least two options are required")

        if any(not isinstance(option, str) or not option.strip() for option in self.options):
            raise ValueError("Options cannot be empty")

        if len(self.options) != len(set(self.options)):
            raise ValueError("Options must be unique")

        if self.type == "TRUE_FALSE" and self.options != ["True", "False"]:
            raise ValueError("True/False options must be True and False")

        if not isinstance(self.correct_answer, list) or not self.correct_answer:
            raise ValueError("Correct answer is required")

        if self.type in ["SINGLE_CHOICE", "TRUE_FALSE"] and len(self.correct_answer) != 1:
            raise ValueError("Only one correct answer is allowed")

        if self.type == "MULTIPLE_SELECT" and len(self.correct_answer) < 1:
            raise ValueError("At least one correct answer is required")

        for answer in self.correct_answer:
            if answer not in self.options:
                raise ValueError("Correct answer must exist in options")

        if self.points is None or self.points <= 0:
            raise ValueError("Points must be greater than zero")

        if self.difficulty not in ["EASY", "MEDIUM", "HARD"]:
            raise ValueError("Invalid difficulty")

        return True

    def edit(self, **changes):

        allowed = [
            "text",
            "type",
            "options",
            "correct_answer",
            "points",
            "difficulty",
            "topic"
        ]

        if self.is_locked:

            new_data = {
                "bank_id": self.bank_id,
                "copied_from_id": self.question_id,
                "text": self.text,
                "type": self.type,
                "options": list(self.options),
                "correct_answer": list(self.correct_answer),
                "points": self.points,
                "difficulty": self.difficulty,
                "topic": self.topic
            }

            for field in allowed:
                if field in changes:
                    new_data[field] = changes[field]

            new_question = Question(**new_data)
            new_question.validate()

            return new_question

        old_values = {
            field: getattr(self, field)
            for field in allowed
        }

        try:
            for field in allowed:
                if field in changes:
                    setattr(self, field, changes[field])

            self.validate()

        except Exception:
            for field, value in old_values.items():
                setattr(self, field, value)
            raise

        return self

    def lock(self):
        self.is_locked = True

    def archive(self):
        self.status = "ARCHIVED"
