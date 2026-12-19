"""Quiz, QuestionBank, and Question Repositories (Bonus 1C)."""
from __future__ import annotations

from ..extensions import db
from ..models.quiz import Question, QuestionBank, Quiz, QuizQuestion
from .base_repository import BaseRepository


class QuizRepository(BaseRepository[Quiz]):
    model = Quiz

    def get_owned_quiz(self, quiz_id: int, instructor_id: int) -> Quiz | None:
        return Quiz.query.filter_by(quiz_id=quiz_id, instructor_id=instructor_id).first()

    def list_by_instructor(self, instructor_id: int) -> list[Quiz]:
        return Quiz.query.filter_by(instructor_id=instructor_id).order_by(Quiz.created_at.desc()).all()

    def list_published_for_courses(self, course_ids: list[int]) -> list[Quiz]:
        if not course_ids:
            return []
        return (
            Quiz.query.filter(Quiz.course_id.in_(course_ids), Quiz.status == "PUBLISHED")
            .order_by(Quiz.opens_at)
            .all()
        )

    def list_quiz_questions_with_details(self, quiz_id: int) -> list[tuple[QuizQuestion, Question]]:
        return (
            db.session.query(QuizQuestion, Question)
            .join(Question, QuizQuestion.question_id == Question.question_id)
            .filter(QuizQuestion.quiz_id == quiz_id)
            .order_by(QuizQuestion.position.asc(), QuizQuestion.quiz_question_id.asc())
            .all()
        )

    def get_quiz_question(self, quiz_question_id: int) -> QuizQuestion | None:
        return db.session.get(QuizQuestion, quiz_question_id)


class QuestionBankRepository(BaseRepository[QuestionBank]):
    model = QuestionBank

    def list_active_by_instructor(self, instructor_id: int) -> list[QuestionBank]:
        return (
            QuestionBank.query.filter_by(instructor_id=instructor_id, is_archived=False)
            .order_by(QuestionBank.created_at.desc())
            .all()
        )

    def get_active_owned(self, bank_id: int, instructor_id: int) -> QuestionBank | None:
        return QuestionBank.query.filter_by(
            bank_id=bank_id, instructor_id=instructor_id, is_archived=False
        ).first()


class QuestionRepository(BaseRepository[Question]):
    model = Question

    def list_active_in_bank(
        self, bank_id: int, topic: str | None = None, difficulty: str | None = None
    ) -> list[Question]:
        query = Question.query.filter_by(bank_id=bank_id, status="ACTIVE")
        if topic:
            query = query.filter(Question.topic == topic)
        if difficulty:
            query = query.filter(Question.difficulty == difficulty)
        return query.order_by(Question.question_id.desc()).all()
