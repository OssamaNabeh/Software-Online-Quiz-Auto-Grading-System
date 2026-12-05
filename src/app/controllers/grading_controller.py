"""
GradingController — FR-14 Automatic Grading & Immutable Grade Storage (Person C).

Per SDD Section 4.1.2, this controller exposes NO HTTP routes; it is invoked
internally by AttemptController right after submission or auto-submission.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from ..extensions import db
from ..models.attempt import Answer, Grade, QuizAttempt
from ..models.quiz import Question, QuizQuestion
from ..strategies.grading_strategy import get_grading_strategy
from ..utils.clock import now


class GradingController:
    @staticmethod
    def grade_attempt(attempt_id: int) -> Grade:
        attempt = db.session.get(QuizAttempt, attempt_id)
        if attempt is None:
            raise ValueError(f"Attempt {attempt_id} not found.")
        if attempt.status not in ("SUBMITTED", "AUTO_SUBMITTED"):
            raise ValueError(f"Attempt {attempt_id} must be finalized before grading.")

        # Idempotent guard (Business Rule C: grades are immutable and never overwritten)
        existing_grade = Grade.query.filter_by(attempt_id=attempt_id).first()
        if existing_grade is not None:
            return existing_grade

        quiz_questions = (
            db.session.query(QuizQuestion, Question)
            .join(Question, QuizQuestion.question_id == Question.question_id)
            .filter(QuizQuestion.quiz_id == attempt.quiz_id)
            .order_by(QuizQuestion.position.asc(), QuizQuestion.quiz_question_id.asc())
            .all()
        )
        saved_by_qq = {
            ans.quiz_question_id: ans
            for ans in Answer.query.filter_by(attempt_id=attempt_id).all()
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
                db.session.add(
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
        db.session.add(grade)
        db.session.commit()
        return grade
