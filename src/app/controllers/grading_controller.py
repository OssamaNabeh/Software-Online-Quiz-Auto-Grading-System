"""
GradingController — FR-14 Automatic Grading & Immutable Grade Storage (Person C).

Per SDD Section 4.1.2, this controller exposes NO HTTP routes; it is invoked
internally by AttemptController right after submission or auto-submission.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from ..models.attempt import Answer, Grade
from ..repositories import AnswerRepository, AttemptRepository, GradeRepository, QuizRepository
from ..strategies.grading_strategy import get_grading_strategy
from ..utils.clock import now


class GradingController:
    attempt_repo = AttemptRepository()
    grade_repo = GradeRepository()
    quiz_repo = QuizRepository()
    answer_repo = AnswerRepository()

    @classmethod
    def grade_attempt(cls, attempt_id: int) -> Grade:
        attempt = cls.attempt_repo.get_by_id(attempt_id)
        if attempt is None:
            raise ValueError(f"Attempt {attempt_id} not found.")
        if attempt.status not in ("SUBMITTED", "AUTO_SUBMITTED"):
            raise ValueError(f"Attempt {attempt_id} must be finalized before grading.")

        # Idempotent guard (Business Rule C: grades are immutable and never overwritten)
        existing_grade = cls.grade_repo.get_by_attempt(attempt_id)
        if existing_grade is not None:
            return existing_grade

        quiz_questions = cls.quiz_repo.list_quiz_questions_with_details(attempt.quiz_id)
        saved_by_qq = {
            ans.quiz_question_id: ans
            for ans in cls.answer_repo.list_by_attempt(attempt_id)
        }

        total_score = Decimal("0.00")
        max_score = Decimal("0.00")
        graded_at = now()

        for qq, question in quiz_questions:
            pts = (
                Decimal(str(qq.points_override))
                if qq.points_override is not None
                else Decimal(str(question.points))
            )
            max_score += pts

            saved = saved_by_qq.get(qq.quiz_question_id)
            selected = list(saved.selected_options) if saved else []
            correct = (
                list(question.correct_answer)
                if isinstance(question.correct_answer, list)
                else [question.correct_answer]
            )

            strategy = get_grading_strategy(question.type)
            is_correct, awarded = strategy.grade(selected, correct, pts)
            total_score += awarded

            if saved is not None:
                saved.is_correct = is_correct
                saved.awarded_points = awarded
            else:
                cls.answer_repo.add(
                    Answer(
                        attempt_id=attempt_id,
                        quiz_question_id=qq.quiz_question_id,
                        selected_options=[],
                        saved_at=graded_at,
                        is_correct=is_correct,
                        awarded_points=awarded,
                    )
                )

        percentage = (
            ((total_score / max_score) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if max_score > 0
            else Decimal("0.00")
        )

        grade = Grade(
            attempt_id=attempt_id,
            total_score=total_score.quantize(Decimal("0.01")),
            max_score=max_score.quantize(Decimal("0.01")),
            percentage=percentage,
            finalized_at=graded_at,
        )
        cls.grade_repo.add(grade)
        cls.grade_repo.commit()
        return grade
