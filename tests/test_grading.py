"""Unit tests for FR-14 Automatic Grading Strategies (Person C)."""

from decimal import Decimal
import pytest

from app.strategies.grading_strategy import get_grading_strategy


def test_single_choice_grading():
    strategy = get_grading_strategy("SINGLE_CHOICE")
    assert strategy.grade(["Singleton"], ["Singleton"], Decimal("2.00")) == (True, Decimal("2.00"))
    assert strategy.grade(["Factory"], ["Singleton"], Decimal("2.00")) == (False, Decimal("0.00"))
    assert strategy.grade([], ["Singleton"], Decimal("2.00")) == (False, Decimal("0.00"))


def test_multiple_select_grading_exact_match():
    strategy = get_grading_strategy("MULTIPLE_SELECT")
    correct = ["Model", "View", "Controller"]
    assert strategy.grade(["Controller", "Model", "View"], correct, Decimal("3.00")) == (
        True,
        Decimal("3.00"),
    )
    assert strategy.grade(["Model", "View"], correct, Decimal("3.00")) == (False, Decimal("0.00"))
    assert strategy.grade(["Model", "View", "Controller", "Compiler"], correct, Decimal("3.00")) == (
        False,
        Decimal("0.00"),
    )


def test_true_false_grading_case_insensitive():
    strategy = get_grading_strategy("TRUE_FALSE")
    assert strategy.grade(["false"], ["False"], Decimal("1.00")) == (True, Decimal("1.00"))
    assert strategy.grade(["True"], ["False"], Decimal("1.00")) == (False, Decimal("0.00"))


def test_unsupported_question_type_raises():
    with pytest.raises(ValueError, match="Unsupported question type"):
        get_grading_strategy("ESSAY")
