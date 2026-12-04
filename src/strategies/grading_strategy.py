"""
Strategy Pattern — Automatic Grading (FR-14, CSAI 203 Lecture 9).

Each question type has its own small, easy-to-test grading strategy:
  - SINGLE_CHOICE: exact single option match
  - MULTIPLE_SELECT: exact set match (all correct options, no wrong ones)
  - TRUE_FALSE: case-insensitive True/False match
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal


class GradingStrategy(ABC):
    """Base interface for grading one question."""

    @abstractmethod
    def grade(
        self,
        selected_options: list[str],
        correct_answer: list[str],
        max_points: Decimal,
    ) -> tuple[bool, Decimal]:
        """Return (is_correct, awarded_points)."""


class SingleChoiceStrategy(GradingStrategy):
    def grade(
        self,
        selected_options: list[str],
        correct_answer: list[str],
        max_points: Decimal,
    ) -> tuple[bool, Decimal]:
        if len(selected_options) == 1 and selected_options == correct_answer:
            return True, max_points
        return False, Decimal("0.00")


class MultipleSelectStrategy(GradingStrategy):
    def grade(
        self,
        selected_options: list[str],
        correct_answer: list[str],
        max_points: Decimal,
    ) -> tuple[bool, Decimal]:
        if selected_options and set(selected_options) == set(correct_answer):
            return True, max_points
        return False, Decimal("0.00")


class TrueFalseStrategy(GradingStrategy):
    def grade(
        self,
        selected_options: list[str],
        correct_answer: list[str],
        max_points: Decimal,
    ) -> tuple[bool, Decimal]:
        if (
            len(selected_options) == 1
            and len(correct_answer) == 1
            and selected_options[0].strip().lower() == correct_answer[0].strip().lower()
        ):
            return True, max_points
        return False, Decimal("0.00")


def get_grading_strategy(question_type: str) -> GradingStrategy:
    """Return the right strategy for the question type."""
    strategies: dict[str, GradingStrategy] = {
        "SINGLE_CHOICE": SingleChoiceStrategy(),
        "MULTIPLE_SELECT": MultipleSelectStrategy(),
        "TRUE_FALSE": TrueFalseStrategy(),
    }
    if question_type not in strategies:
        raise ValueError(f"Unsupported question type: {question_type}")
    return strategies[question_type]
