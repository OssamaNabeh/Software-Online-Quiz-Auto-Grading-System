"""
Sample seed script for demoing Part C (FR-11 to FR-15: Quiz Taking & Auto-Grading).
Creates 1 Instructor, 1 Student, 1 Course (CSAI 203), and 1 Published Quiz with 3 questions.
"""

from __future__ import annotations

import json
from datetime import timedelta

from werkzeug.security import generate_password_hash

from src.core.db_singleton import DatabaseConnection, utc_now


def seed_sample_quiz(db: DatabaseConnection | None = None) -> dict[str, int]:
    db = db or DatabaseConnection()
    if db.engine == "sqlite":
        db.init_sqlite_schema()

    existing = db.fetchone("SELECT quiz_id FROM quizzes LIMIT 1")
    if existing:
        student = db.fetchone("SELECT user_id FROM users WHERE role = 'STUDENT' LIMIT 1")
        return {"quiz_id": int(existing["quiz_id"]), "student_id": int(student["user_id"])}

    now = utc_now()

    instructor_id = db.execute(
        """
        INSERT INTO users (full_name, email, password_hash, role, created_at)
        VALUES (%s, %s, %s, 'INSTRUCTOR', %s)
        """,
        ("Dr. Mohamed Rakha", "instructor@zewailcity.edu.eg", generate_password_hash("Instructor@1234"), now),
    )
    student_id = db.execute(
        """
        INSERT INTO users (full_name, email, password_hash, role, university_id, created_at)
        VALUES (%s, %s, %s, 'STUDENT', '202402487', %s)
        """,
        ("Osama Nabih", "osama@zewailcity.edu.eg", generate_password_hash("Student@1234"), now),
    )

    course_id = db.execute(
        """
        INSERT INTO courses (code, title, term, instructor_id)
        VALUES ('CSAI 203', 'Introduction to Software Engineering', 'Fall 2026', %s)
        """,
        (instructor_id,),
    )
    db.execute(
        "INSERT INTO enrollments (course_id, student_id, enrolled_at) VALUES (%s, %s, %s)",
        (course_id, student_id, now),
    )

    bank_id = db.execute(
        """
        INSERT INTO question_banks (name, topic, instructor_id, created_at)
        VALUES ('CSAI 203 Quiz Bank', 'Software Engineering', %s, %s)
        """,
        (instructor_id, now),
    )

    q1 = db.execute(
        """
        INSERT INTO questions (bank_id, text, type, options, correct_answer, points, difficulty)
        VALUES (%s, %s, 'SINGLE_CHOICE', %s, %s, 2.0, 'EASY')
        """,
        (
            bank_id,
            "Which design pattern guarantees a class has only one shared instance?",
            json.dumps(["Singleton", "Factory", "Strategy", "Observer"]),
            json.dumps(["Singleton"]),
        ),
    )
    q2 = db.execute(
        """
        INSERT INTO questions (bank_id, text, type, options, correct_answer, points, difficulty)
        VALUES (%s, %s, 'MULTIPLE_SELECT', %s, %s, 3.0, 'MEDIUM')
        """,
        (
            bank_id,
            "Select all layers of the MVC architectural pattern:",
            json.dumps(["Model", "View", "Controller", "Compiler"]),
            json.dumps(["Model", "View", "Controller"]),
        ),
    )
    q3 = db.execute(
        """
        INSERT INTO questions (bank_id, text, type, options, correct_answer, points, difficulty)
        VALUES (%s, %s, 'TRUE_FALSE', %s, %s, 1.0, 'EASY')
        """,
        (
            bank_id,
            "Resuming an in-progress quiz resets the student's countdown timer back to full duration.",
            json.dumps(["True", "False"]),
            json.dumps(["False"]),
        ),
    )

    quiz_id = db.execute(
        """
        INSERT INTO quizzes (
            course_id, instructor_id, title, description, duration_minutes,
            opens_at, closes_at, status, shuffle_questions, grade_policy, created_at
        ) VALUES (%s, %s, %s, %s, 15, %s, %s, 'PUBLISHED', 0, 'FIRST', %s)
        """,
        (
            course_id,
            instructor_id,
            "Quiz 1: Software Architecture & Design Patterns",
            "Demo quiz covering FR-11 to FR-15 (Countdown, Autosave, Submit, Auto-Grading).",
            now - timedelta(hours=1),
            now + timedelta(days=7),
            now,
        ),
    )

    db.execute(
        "INSERT INTO quiz_questions (quiz_id, question_id, position) VALUES (%s, %s, 1)",
        (quiz_id, q1),
    )
    db.execute(
        "INSERT INTO quiz_questions (quiz_id, question_id, position) VALUES (%s, %s, 2)",
        (quiz_id, q2),
    )
    db.execute(
        "INSERT INTO quiz_questions (quiz_id, question_id, position) VALUES (%s, %s, 3)",
        (quiz_id, q3),
    )

    return {"quiz_id": int(quiz_id), "student_id": int(student_id)}


if __name__ == "__main__":
    info = seed_sample_quiz()
    print(f"Seeded sample quiz_id={info['quiz_id']}, student_id={info['student_id']}")
