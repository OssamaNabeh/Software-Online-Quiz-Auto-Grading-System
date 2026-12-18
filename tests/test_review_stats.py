from datetime import timedelta
from decimal import Decimal
import csv
import io

from app.extensions import db
from app.models import (
    QuestionBank,
    Question,
    Quiz,
    QuizQuestion,
    QuizAttempt,
    Answer,
    Grade
)
from app.utils.clock import now
from conftest import login


def create_review_data(world):

    bank = QuestionBank(
        name="Review Bank",
        instructor_id=world["inst"].user_id
    )

    db.session.add(bank)
    db.session.flush()

    question = Question(
        bank_id=bank.bank_id,
        text="What is Python?",
        type="SINGLE_CHOICE",
        options=["Language", "Database"],
        correct_answer=["Language"],
        points=2
    )

    quiz = Quiz(
        course_id=world["course"].course_id,
        instructor_id=world["inst"].user_id,
        title="Review Quiz",
        duration_minutes=30,
        opens_at=now(),
        closes_at=now() + timedelta(days=1),
        status="PUBLISHED",
        grade_policy="FIRST"
    )

    db.session.add_all([question, quiz])
    db.session.flush()

    quiz_question = QuizQuestion(
        quiz_id=quiz.quiz_id,
        question_id=question.question_id,
        position=1
    )

    db.session.add(quiz_question)
    db.session.flush()

    for student, score in [
        (world["s1"], Decimal("80.00")),
        (world["s2"], Decimal("100.00"))
    ]:

        attempt = QuizAttempt(
            quiz_id=quiz.quiz_id,
            student_id=student.user_id,
            attempt_number=1,
            deadline_at=now() + timedelta(minutes=30),
            submitted_at=now(),
            status="SUBMITTED"
        )

        db.session.add(attempt)
        db.session.flush()

        answer = Answer(
            attempt_id=attempt.attempt_id,
            quiz_question_id=quiz_question.quiz_question_id,
            selected_options=["Language"],
            is_correct=True,
            awarded_points=Decimal("2.00")
        )

        grade = Grade(
            attempt_id=attempt.attempt_id,
            total_score=score,
            max_score=Decimal("100.00"),
            percentage=score
        )

        db.session.add_all([answer, grade])

    db.session.commit()

    return quiz


def test_list_attempts(client, world):

    quiz = create_review_data(world)

    login(client, "inst@t.test")

    response = client.get(
        f"/instructor/quizzes/{quiz.quiz_id}/attempts"
    )

    assert response.status_code == 200
    assert len(response.json) == 2


def test_review_attempt(client, world):

    quiz = create_review_data(world)

    login(client, "inst@t.test")

    attempts = client.get(
        f"/instructor/quizzes/{quiz.quiz_id}/attempts"
    )

    attempt_id = attempts.json[0]["attempt_id"]

    response = client.get(
        f"/instructor/quizzes/attempts/{attempt_id}"
    )

    assert response.status_code == 200
    assert len(response.json["answers"]) == 1


def test_statistics(client, world):

    quiz = create_review_data(world)

    login(client, "inst@t.test")

    response = client.get(
        f"/instructor/quizzes/{quiz.quiz_id}/statistics"
    )

    assert response.status_code == 200

    data = response.json

    assert data["attempts"] == 2
    assert data["mean"] == 90
    assert data["median"] == 90
    assert data["minimum"] == 80
    assert data["maximum"] == 100


def test_export_grades_csv(client, world):

    quiz = create_review_data(world)

    login(client, "inst@t.test")

    response = client.get(
        f"/instructor/quizzes/{quiz.quiz_id}/export"
    )

    assert response.status_code == 200
    assert "text/csv" in response.content_type

    rows = list(
        csv.reader(io.StringIO(response.data.decode("utf-8")))
    )

    assert rows[0] == [
        "Student ID",
        "Student Name",
        "Score"
    ]

    assert len(rows) == 3


def test_other_instructor_cannot_view_quiz(client, world):

    quiz = create_review_data(world)

    login(client, "inst2@t.test")

    response = client.get(
        f"/instructor/quizzes/{quiz.quiz_id}/attempts"
    )

    assert response.status_code == 404