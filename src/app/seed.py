"""Demo/seed data. First administrator is created at deployment (SRS A-2). Idempotent."""
from datetime import timedelta
from .extensions import db
from .seed_questions import seed_questions
from .models import (
    Administrator,
    Course,
    Enrollment,
    Instructor,
    Question,
    QuestionBank,
    Quiz,
    QuizQuestion,
    Student,
)
from .utils.clock import now


def _get_or_create(model, defaults=None, **lookup):
    obj = model.query.filter_by(**lookup).first()
    if obj:
        return obj
    obj = model(**lookup, **(defaults or {}))
    db.session.add(obj)
    db.session.flush()
    return obj


def seed_demo_data():
    admin = _get_or_create(Administrator, email="admin@quiz.test", defaults={"full_name": "System Admin", "password_hash": "x"})
    admin.set_password("Admin#12345")
    inst = _get_or_create(Instructor, email="instructor@quiz.test", defaults={"full_name": "Dr. Demo Instructor", "password_hash": "x"})
    inst.set_password("Instructor#123")
    students = []
    for i, name in enumerate(["Osama Nabih", "Rawda Kamal", "Eman Mostafa"], start=1):
        s = _get_or_create(Student, email=f"student{i}@quiz.test",
                           defaults={"full_name": name, "password_hash": "x", "university_id": f"2024000{i}"})
        s.set_password("Student#1234")
        students.append(s)
    course = _get_or_create(Course, code="CSAI 203", term="Fall 2026",
                            defaults={"title": "Introduction to Software Engineering", "instructor_id": inst.user_id})
    for s in students[:2]:
        if not course.is_enrolled(s.user_id):
            db.session.add(Enrollment(course_id=course.course_id, student_id=s.user_id))
    # sample published quizzes so the FR-10 dashboard has data (Person B seeds real questions)
    n = now()
    for title, o, c in [("Databases - Midterm", -1, 5), ("Software Eng. - Quiz 2", 2, 3)]:
        if not Quiz.query.filter_by(title=title).first():
            db.session.add(Quiz(course_id=course.course_id, instructor_id=inst.user_id, title=title,
                                duration_minutes=45, opens_at=n + timedelta(days=o), closes_at=n + timedelta(days=c),
                                status="PUBLISHED"))
    db.session.flush()

    midterm = Quiz.query.filter_by(title="Databases - Midterm").first()
    if midterm:
        seed_questions(inst, midterm)

    db.session.commit()