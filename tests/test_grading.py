"""
Unit Tests for FR-14 Automatic Grading & Immutable Grades (Business Rule C).
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from src.core.db_singleton import utc_now
from src.models.quiz_attempt_models import Grade
from src.strategies.grading_strategy import get_grading_strategy


def test_single_choice_grading() -> None:
    strategy = get_grading_strategy("SINGLE_CHOICE")
    assert strategy.grade(["Singleton"], ["Singleton"], Decimal("2.00")) == (True, Decimal("2.00"))
    assert strategy.grade(["Factory"], ["Singleton"], Decimal("2.00")) == (False, Decimal("0.00"))
    assert strategy.grade([], ["Singleton"], Decimal("2.00")) == (False, Decimal("0.00"))


def test_multiple_select_grading_exact_match() -> None:
    strategy = get_grading_strategy("MULTIPLE_SELECT")
    correct = ["Model", "View", "Controller"]

    # Order does not matter as long as the exact set matches
    assert strategy.grade(["Controller", "Model", "View"], correct, Decimal("3.00")) == (
        True,
        Decimal("3.00"),
    )
    # Partial match -> 0 points
    assert strategy.grade(["Model", "View"], correct, Decimal("3.00")) == (
        False,
        Decimal("0.00"),
    )
    # Extra wrong option -> 0 points
    assert strategy.grade(["Model", "View", "Controller", "Compiler"], correct, Decimal("3.00")) == (
        False,
        Decimal("0.00"),
    )


def test_true_false_grading_case_insensitive() -> None:
    strategy = get_grading_strategy("TRUE_FALSE")
    assert strategy.grade(["false"], ["False"], Decimal("1.00")) == (True, Decimal("1.00"))
    assert strategy.grade(["True"], ["False"], Decimal("1.00")) == (False, Decimal("0.00"))


def test_grade_model_is_immutable() -> None:
    grade = Grade(
        grade_id=1,
        attempt_id=1,
        total_score=Decimal("5.00"),
        max_score=Decimal("6.00"),
        percentage=Decimal("83.33"),
        finalized_at=utc_now(),
    )
    with pytest.raises(FrozenInstanceError):
        grade.total_score = Decimal("6.00")  # type: ignore[misc]
