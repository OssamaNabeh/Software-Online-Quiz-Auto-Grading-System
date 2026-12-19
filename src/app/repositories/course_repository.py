"""Course & Enrollment Repository (Bonus 1C)."""
from __future__ import annotations

from ..models.course import Course, Enrollment
from .base_repository import BaseRepository


class CourseRepository(BaseRepository[Course]):
    model = Course

    def list_all_ordered(self) -> list[Course]:
        return Course.query.order_by(Course.code).all()

    def list_by_instructor(self, instructor_id: int) -> list[Course]:
        return Course.query.filter_by(instructor_id=instructor_id).order_by(Course.code).all()

    def get_by_code_and_term(self, code: str, term: str) -> Course | None:
        return Course.query.filter_by(code=code, term=term).first()

    def count_all(self) -> int:
        return Course.query.count()

    def get_enrolled_course_ids(self, student_id: int) -> list[int]:
        return [e.course_id for e in Enrollment.query.filter_by(student_id=student_id).all()]

    def count_enrollments(self, course_id: int) -> int:
        return Enrollment.query.filter_by(course_id=course_id).count()
