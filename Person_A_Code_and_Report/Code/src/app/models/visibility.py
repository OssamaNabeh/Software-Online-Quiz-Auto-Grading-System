"""ResultVisibilitySetting model (FR-19). Extended by the result-release owner later."""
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
