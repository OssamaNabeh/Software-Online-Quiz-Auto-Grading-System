"""Strategy Pattern for Automatic Grading (FR-14 — Person C)."""

from .grading_strategy import (
    GradingStrategy,
    MultipleSelectStrategy,
    SingleChoiceStrategy,
    TrueFalseStrategy,
    get_grading_strategy,
)

__all__ = [
    "GradingStrategy",
    "SingleChoiceStrategy",
    "MultipleSelectStrategy",
    "TrueFalseStrategy",
    "get_grading_strategy",
]
