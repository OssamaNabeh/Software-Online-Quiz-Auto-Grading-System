"""Domain Models for Part C (FR-11 to FR-15) — pure Python, no Flask/SQL."""

from src.models.quiz_attempt_models import Answer, Grade, QuizAttempt

__all__ = ["QuizAttempt", "Answer", "Grade"]
