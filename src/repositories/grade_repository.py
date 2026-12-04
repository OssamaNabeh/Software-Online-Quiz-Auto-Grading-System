"""
GradeRepository — SQL data access for FR-14 (Automatic Grading & Immutable Grades).

Business Rule C: Grades are INSERT-only (never overwritten by later attempts).
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal

from src.core.db_singleton import DatabaseConnection, utc_now
from src.models.quiz_attempt_models import Grade


class GradeRepository:
    def __init__(self, db: DatabaseConnection | None = None) -> None:
        self.db = db or DatabaseConnection()

    def find_by_attempt(self, attempt_id: int) -> Grade | None:
        row = self.db.fetchone(
            "SELECT * FROM grades WHERE attempt_id = %s", (attempt_id,)
        )
        return Grade.from_row(row) if row else None

    def save_answer_grade(
        self,
        attempt_id: int,
        quiz_question_id: int,
        is_correct: bool,
        awarded_points: Decimal,
    ) -> None:
        """Store per-question grading result (creates 0-point row if unanswered)."""
        existing = self.db.fetchone(
            "SELECT answer_id FROM answers WHERE attempt_id = %s AND quiz_question_id = %s",
            (attempt_id, quiz_question_id),
        )
        if existing:
            self.db.execute(
                "UPDATE answers SET is_correct = %s, awarded_points = %s WHERE answer_id = %s",
                (is_correct, awarded_points, existing["answer_id"]),
            )
        else:
            self.db.execute(
                """
                INSERT INTO answers (
                    attempt_id, quiz_question_id, selected_options, saved_at,
                    is_correct, awarded_points
                ) VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (attempt_id, quiz_question_id, json.dumps([]), utc_now(), is_correct, awarded_points),
            )

    def create_immutable_grade(
        self,
        attempt_id: int,
        total_score: Decimal,
        max_score: Decimal,
        percentage: Decimal,
        finalized_at: datetime | None = None,
    ) -> Grade:
        """Insert a permanent Grade row (returns existing grade if already graded)."""
        existing = self.find_by_attempt(attempt_id)
        if existing is not None:
            return existing

        now = finalized_at or utc_now()
        self.db.execute(
            """
            INSERT INTO grades (attempt_id, total_score, max_score, percentage, finalized_at)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (attempt_id, total_score, max_score, percentage, now),
        )
        return self.find_by_attempt(attempt_id)  # type: ignore[return-value]
