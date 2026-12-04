"""
GradingController — FR-14 Automatic Grading (SDD Section 4.1.2).

Called internally by AttemptController right after an attempt is submitted
or auto-submitted. Uses the Strategy Pattern (`get_grading_strategy`) to grade
SINGLE_CHOICE, MULTIPLE_SELECT, and TRUE_FALSE questions and saves one
immutable Grade row.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from src.models.quiz_attempt_models import Grade
from src.repositories.attempt_repository import AttemptRepository
from src.repositories.grade_repository import GradeRepository
from src.strategies.grading_strategy import get_grading_strategy


class GradingController:
    @staticmethod
    def grade_attempt(attempt_id: int) -> Grade:
        attempt_repo = AttemptRepository()
        grade_repo = GradeRepository()

        attempt = attempt_repo.find_by_id(attempt_id)
        if attempt is None:
            raise ValueError(f"Attempt {attempt_id} not found.")
        if not attempt.is_finalized:
            raise ValueError(f"Attempt {attempt_id} must be submitted before grading.")

        # Idempotent guard: never overwrite an existing Grade
        existing = grade_repo.find_by_attempt(attempt_id)
        if existing is not None:
            return existing

        questions = attempt_repo.get_quiz_questions(attempt.quiz_id)
        saved_by_qq = {
            ans.quiz_question_id: ans
            for ans in attempt_repo.get_answers_for_attempt(attempt_id)
        }

        total_score = Decimal("0.00")
        max_score = Decimal("0.00")

        for q in questions:
            qq_id = int(q["quiz_question_id"])
            q_points = Decimal(str(q["effective_points"]))
            max_score += q_points

            saved = saved_by_qq.get(qq_id)
            selected = saved.selected_options if saved else []

            strategy = get_grading_strategy(q["type"])
            is_correct, awarded = strategy.grade(selected, q["correct_answer"], q_points)
            total_score += awarded

            grade_repo.save_answer_grade(attempt_id, qq_id, is_correct, awarded)

        percentage = (
            ((total_score / max_score) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if max_score > 0
            else Decimal("0.00")
        )

        return grade_repo.create_immutable_grade(
            attempt_id=attempt_id,
            total_score=total_score.quantize(Decimal("0.01")),
            max_score=max_score.quantize(Decimal("0.01")),
            percentage=percentage,
        )
