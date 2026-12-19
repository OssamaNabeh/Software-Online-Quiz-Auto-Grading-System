"""Attempt, Answer, and Grade Repositories (Bonus 1C)."""
from __future__ import annotations

from datetime import datetime

from ..extensions import db
from ..models.attempt import Answer, Grade, QuizAttempt
from .base_repository import BaseRepository


class AttemptRepository(BaseRepository[QuizAttempt]):
    model = QuizAttempt

    def list_by_quiz(self, quiz_id: int, ordered: bool = True) -> list[QuizAttempt]:
        query = QuizAttempt.query.filter_by(quiz_id=quiz_id)
        if ordered:
            query = query.order_by(QuizAttempt.attempt_number)
        return query.all()

    def has_student_attempt(self, quiz_id: int, student_id: int) -> bool:
        return QuizAttempt.query.filter_by(quiz_id=quiz_id, student_id=student_id).first() is not None

    def list_expired_in_progress(self, current_time: datetime) -> list[QuizAttempt]:
        return (
            QuizAttempt.query.filter(
                QuizAttempt.status == "IN_PROGRESS",
                QuizAttempt.deadline_at <= current_time,
            )
            .order_by(QuizAttempt.deadline_at.asc())
            .all()
        )

    def finalize_atomic(self, attempt_id: int, final_status: str, submitted_at: datetime) -> int:
        updated = (
            db.session.query(QuizAttempt)
            .filter(
                QuizAttempt.attempt_id == attempt_id,
                QuizAttempt.status == "IN_PROGRESS",
            )
            .update(
                {"status": final_status, "submitted_at": submitted_at},
                synchronize_session=False,
            )
        )
        db.session.commit()
        return updated


class AnswerRepository(BaseRepository[Answer]):
    model = Answer

    def list_by_attempt(self, attempt_id: int) -> list[Answer]:
        return Answer.query.filter_by(attempt_id=attempt_id).all()

    def list_submitted_for_quiz_question(self, quiz_id: int, quiz_question_id: int) -> list[Answer]:
        return (
            Answer.query.join(QuizAttempt, Answer.attempt_id == QuizAttempt.attempt_id)
            .filter(
                QuizAttempt.quiz_id == quiz_id,
                QuizAttempt.status.in_(["SUBMITTED", "AUTO_SUBMITTED"]),
                Answer.quiz_question_id == quiz_question_id,
            )
            .all()
        )


class GradeRepository(BaseRepository[Grade]):
    model = Grade

    def get_by_attempt(self, attempt_id: int) -> Grade | None:
        return Grade.query.filter_by(attempt_id=attempt_id).first()
