"""
Domain Models for Quiz Taking & Auto-Grading (FR-11 to FR-15).

Strict MVC rule: Models hold data and entity rules only — no Flask or SQL code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from src.core.db_singleton import utc_now


def parse_dt(value: Any) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    text = str(value).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return datetime.fromisoformat(str(value))


@dataclass
class QuizAttempt:
    """Represents one student's attempt on a quiz (`quiz_attempts` table)."""

    attempt_id: int | None
    quiz_id: int
    student_id: int
    attempt_number: int
    started_at: datetime
    deadline_at: datetime
    authorization_id: int | None = None
    submitted_at: datetime | None = None
    status: str = "IN_PROGRESS"

    def __post_init__(self) -> None:
        self.started_at = parse_dt(self.started_at)  # type: ignore[assignment]
        self.deadline_at = parse_dt(self.deadline_at)  # type: ignore[assignment]
        self.submitted_at = parse_dt(self.submitted_at)

    @property
    def is_finalized(self) -> bool:
        """Once SUBMITTED or AUTO_SUBMITTED, an attempt is locked forever."""
        return self.status in ("SUBMITTED", "AUTO_SUBMITTED")

    def is_expired(self, now: datetime | None = None) -> bool:
        """Server clock is the single source of truth for expiration."""
        return (now or utc_now()) > self.deadline_at

    def remaining_seconds(self, now: datetime | None = None) -> int:
        """Remaining time in seconds calculated from the server deadline."""
        if self.is_finalized:
            return 0
        delta = int((self.deadline_at - (now or utc_now())).total_seconds())
        return max(0, delta)

    def to_dict(self, now: datetime | None = None) -> dict[str, Any]:
        return {
            "attempt_id": self.attempt_id,
            "quiz_id": self.quiz_id,
            "student_id": self.student_id,
            "authorization_id": self.authorization_id,
            "attempt_number": self.attempt_number,
            "started_at": self.started_at.isoformat(),
            "deadline_at": self.deadline_at.isoformat(),
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "status": self.status,
            "remaining_seconds": self.remaining_seconds(now=now),
        }

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> QuizAttempt:
        return cls(
            attempt_id=row.get("attempt_id"),
            quiz_id=int(row["quiz_id"]),
            student_id=int(row["student_id"]),
            authorization_id=row.get("authorization_id"),
            attempt_number=int(row["attempt_number"]),
            started_at=row["started_at"],
            deadline_at=row["deadline_at"],
            submitted_at=row.get("submitted_at"),
            status=row["status"],
        )


@dataclass
class Answer:
    """Represents one saved student answer (`answers` table — FR-12)."""

    answer_id: int | None
    attempt_id: int
    quiz_question_id: int
    selected_options: list[str]
    saved_at: datetime
    is_correct: bool | None = None
    awarded_points: Decimal | None = None

    def __post_init__(self) -> None:
        if isinstance(self.selected_options, str):
            self.selected_options = json.loads(self.selected_options)
        self.saved_at = parse_dt(self.saved_at)  # type: ignore[assignment]
        if self.is_correct is not None:
            self.is_correct = bool(self.is_correct)
        if self.awarded_points is not None:
            self.awarded_points = Decimal(str(self.awarded_points))

    def to_dict(self) -> dict[str, Any]:
        return {
            "answer_id": self.answer_id,
            "attempt_id": self.attempt_id,
            "quiz_question_id": self.quiz_question_id,
            "selected_options": self.selected_options,
            "saved_at": self.saved_at.isoformat(),
        }

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Answer:
        return cls(
            answer_id=row.get("answer_id"),
            attempt_id=int(row["attempt_id"]),
            quiz_question_id=int(row["quiz_question_id"]),
            selected_options=row["selected_options"],
            saved_at=row["saved_at"],
            is_correct=row.get("is_correct"),
            awarded_points=row.get("awarded_points"),
        )


@dataclass(frozen=True)
class Grade:
    """
    Immutable Grade record (`grades` table — FR-14 & Business Rule C).
    `frozen=True` guarantees a Grade object cannot be overwritten in memory.
    """

    grade_id: int | None
    attempt_id: int
    total_score: Decimal
    max_score: Decimal
    percentage: Decimal
    finalized_at: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "grade_id": self.grade_id,
            "attempt_id": self.attempt_id,
            "total_score": float(self.total_score),
            "max_score": float(self.max_score),
            "percentage": float(self.percentage),
            "finalized_at": self.finalized_at.isoformat(),
        }

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Grade:
        return cls(
            grade_id=row.get("grade_id"),
            attempt_id=int(row["attempt_id"]),
            total_score=Decimal(str(row["total_score"])),
            max_score=Decimal(str(row["max_score"])),
            percentage=Decimal(str(row["percentage"])),
            finalized_at=parse_dt(row["finalized_at"]),  # type: ignore[arg-type]
        )
