from datetime import timedelta

from app.extensions import db
from app.models import Question, QuestionBank, Quiz
from app.utils.clock import now
from conftest import login


def create_question(world):

    bank = QuestionBank(
        name="Quiz Test Bank",
        instructor_id=world["inst"].user_id
    )

    db.session.add(bank)
    db.session.flush()

    question = Question(
        bank_id=bank.bank_id,
        text="What is HTML?",
        type="SINGLE_CHOICE",
        options=["Language", "Database"],
        correct_answer=["Language"],
        points=2,
        difficulty="EASY"
    )

    db.session.add(question)
    db.session.commit()

    return question


def quiz_data(world, question=None):

    data = {
        "course_id": world["course"].course_id,
        "title": "Test Quiz",
        "description": "Test Description",
        "duration_minutes": 30,
        "opens_at": (now() + timedelta(days=1)).isoformat(),
        "closes_at": (now() + timedelta(days=2)).isoformat(),
        "grade_policy": "FIRST",
        "mode": "manual",
        "questions": []
    }

    if question:
        data["questions"] = [
            {"question_id": question.question_id}
        ]

    return data


def test_create_quiz(client, world):

    login(client, "inst@t.test")

    question = create_question(world)

    response = client.post(
        "/quizzes/",
        json=quiz_data(world, question)
    )

    assert response.status_code == 201


def test_invalid_quiz_duration(client, world):

    login(client, "inst@t.test")

    data = quiz_data(world)
    data["duration_minutes"] = 0

    response = client.post("/quizzes/", json=data)

    assert response.status_code == 400


def test_publish_quiz(client, world):

    login(client, "inst@t.test")

    question = create_question(world)

    response = client.post(
        "/quizzes/",
        json=quiz_data(world, question)
    )

    quiz_id = response.json["quiz_id"]

    result = client.patch(
        f"/quizzes/{quiz_id}/publish"
    )

    assert result.status_code == 200

    quiz = db.session.get(Quiz, quiz_id)

    assert quiz.status == "PUBLISHED"
    assert question.is_locked is True


def test_publish_empty_quiz(client, world):

    login(client, "inst@t.test")

    response = client.post(
        "/quizzes/",
        json=quiz_data(world)
    )

    quiz_id = response.json["quiz_id"]

    result = client.patch(
        f"/quizzes/{quiz_id}/publish"
    )

    assert result.status_code == 400


def test_edit_published_quiz(client, world):

    login(client, "inst@t.test")

    question = create_question(world)

    response = client.post(
        "/quizzes/",
        json=quiz_data(world, question)
    )

    quiz_id = response.json["quiz_id"]

    client.patch(f"/quizzes/{quiz_id}/publish")

    result = client.put(
        f"/quizzes/{quiz_id}",
        json={"title": "Changed Quiz"}
    )

    assert result.status_code == 400


def test_unpublish_quiz(client, world):

    login(client, "inst@t.test")

    question = create_question(world)

    response = client.post(
        "/quizzes/",
        json=quiz_data(world, question)
    )

    quiz_id = response.json["quiz_id"]

    client.patch(f"/quizzes/{quiz_id}/publish")

    result = client.patch(
        f"/quizzes/{quiz_id}/unpublish"
    )

    assert result.status_code == 200

    quiz = db.session.get(Quiz, quiz_id)

    assert quiz.status == "DRAFT"


def test_quiz_window_shorter_than_duration(client, world):

    login(client, "inst@t.test")

    data = quiz_data(world)

    start = now() + timedelta(days=1)

    data["opens_at"] = start.isoformat()
    data["closes_at"] = (
        start + timedelta(minutes=20)
    ).isoformat()

    response = client.post("/quizzes/", json=data)

    assert response.status_code == 400