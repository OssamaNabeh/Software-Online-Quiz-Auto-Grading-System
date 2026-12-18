from app.extensions import db
from app.models import Question, QuestionBank, Quiz, QuizQuestion, QuizAttempt
from app.utils.clock import now
from datetime import timedelta
from conftest import login


def create_bank(client):
    return client.post(
        "/question-banks/",
        json={
            "name": "Test Bank",
            "topic": "Programming"
        }
    )


def create_question(client, bank_id):

    return client.post(
        "/questions/",
        json={
            "bank_id": bank_id,
            "text": "What is Python?",
            "type": "SINGLE_CHOICE",
            "options": ["Language", "Database"],
            "correct_answer": ["Language"],
            "points": 2,
            "difficulty": "EASY"
        }
    )


def test_create_question(client, world):

    login(client, "inst@t.test")

    bank = create_bank(client)
    print("BANK STATUS:", bank.status_code)
    print("BANK RESPONSE:", bank.get_data(as_text=True))
    bank_id = bank.json["bank_id"]

    response = create_question(client, bank_id)

    assert response.status_code == 201


def test_create_question_invalid(client, world):

    login(client, "inst@t.test")

    bank = create_bank(client)

    response = client.post(
        "/questions/",
        json={
            "bank_id": bank.json["bank_id"],
            "text": "",
            "type": "SINGLE_CHOICE",
            "options": ["A", "B"],
            "correct_answer": ["A"],
            "points": 1
        }
    )

    assert response.status_code == 400


def test_question_wrong_bank(client, world):

    login(client, "inst@t.test")

    response = client.post(
        "/questions/",
        json={
            "bank_id": 999,
            "text": "Test",
            "type": "SINGLE_CHOICE",
            "options": ["A", "B"],
            "correct_answer": ["A"],
            "points": 1
        }
    )

    assert response.status_code == 404


def test_archive_question(client, world):

    login(client, "inst@t.test")

    bank = create_bank(client)
    question = create_question(client, bank.json["bank_id"])

    question_id = question.json["question_id"]

    response = client.patch(
        f"/questions/{question_id}/archive"
    )

    assert response.status_code == 200

    saved = db.session.get(Question, question_id)

    assert saved.status == "ARCHIVED"


def test_locked_question_copy_on_edit(client, world):

    login(client, "inst@t.test")

    bank = QuestionBank(
        name="Locked Bank",
        instructor_id=world["inst"].user_id
    )

    db.session.add(bank)
    db.session.flush()

    question = Question(
        bank_id=bank.bank_id,
        text="Old Question",
        type="SINGLE_CHOICE",
        options=["A", "B"],
        correct_answer=["A"],
        points=1,
        is_locked=True
    )

    quiz = Quiz(
        course_id=world["course"].course_id,
        instructor_id=world["inst"].user_id,
        title="Locked Quiz",
        duration_minutes=30,
        opens_at=now(),
        closes_at=now() + timedelta(days=1)
    )

    db.session.add_all([question, quiz])
    db.session.flush()

    item = QuizQuestion(
        quiz_id=quiz.quiz_id,
        question_id=question.question_id,
        position=1
    )

    attempt = QuizAttempt(
        quiz_id=quiz.quiz_id,
        student_id=world["s1"].user_id,
        attempt_number=1,
        deadline_at=now() + timedelta(minutes=30),
        status="SUBMITTED"
    )

    db.session.add_all([item, attempt])
    db.session.commit()

    response = client.put(
        f"/questions/{question.question_id}",
        json={"text": "New Question"}
    )

    assert response.status_code == 200

    new_question = db.session.get(
        Question,
        response.json["question_id"]
    )

    assert new_question.copied_from_id == question.question_id
    assert new_question.text == "New Question"
    assert question.text == "Old Question"