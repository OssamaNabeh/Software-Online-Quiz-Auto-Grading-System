"""Model layer: domain classes + data access. No Flask request/session objects here."""
from .user import User, Administrator, Instructor, Student
from .course import Course, Enrollment
from .quiz import QuestionBank, Question, Quiz, QuizQuestion
from .attempt import QuizAttempt, Answer, Grade, AttemptAuthorization
from .visibility import ResultVisibilitySetting
from .audit import AuditRecord

__all__ = [
    "User", "Administrator", "Instructor", "Student", "Course", "Enrollment",
    "QuestionBank", "Question", "Quiz", "QuizQuestion", "QuizAttempt", "Answer",
    "Grade", "AttemptAuthorization", "ResultVisibilitySetting", "AuditRecord",
]
