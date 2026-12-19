"""Repository Layer package (Bonus 1C).

Isolates SQLAlchemy queries behind cohesive, domain-oriented repositories so
Flask Blueprint controllers remain decoupled from database persistence details.
"""
from .attempt_repository import AnswerRepository, AttemptRepository, GradeRepository
from .base_repository import BaseRepository
from .course_repository import CourseRepository
from .quiz_repository import QuestionBankRepository, QuestionRepository, QuizRepository
from .user_repository import AuditRepository, UserRepository

__all__ = [
    "BaseRepository",
    "UserRepository",
    "AuditRepository",
    "CourseRepository",
    "QuizRepository",
    "QuestionBankRepository",
    "QuestionRepository",
    "AttemptRepository",
    "AnswerRepository",
    "GradeRepository",
]
