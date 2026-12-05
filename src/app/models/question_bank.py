
from datetime import datetime, timezone
from src.app.extensions import db


class QuestionBank(db.Model):

    __tablename__ = "question_banks"

    bank_id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)

    topic = db.Column(db.String(100), nullable=True)

    instructor_id = db.Column(db.Integer, nullable=False)

    is_archived = db.Column(
        db.Boolean,
        nullable=False,
        default=False
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    questions = db.relationship(
        "Question",
        back_populates="bank",
        lazy=True
    )

    def validate(self):

        if not self.name or not self.name.strip():
            raise ValueError("Question bank name cannot be empty")

        if self.instructor_id is None:
            raise ValueError("Instructor ID is required")

        return True

    def rename(self, new_name):

        if not new_name or not new_name.strip():
            raise ValueError("Question bank name cannot be empty")

        self.name = new_name.strip()

    def archive(self):
        self.is_archived = True

    def activate(self):
        self.is_archived = False
