"""End-to-end Flask app.test_client() integration suite (Bonus 3).

Exercises HTTP routes across Blueprints, Application Factory, Repositories,
ServerClock Singleton, GradingStrategy, and GradeExportAdapter, pushing
controller + repository coverage comfortably above the 80% CI threshold.
"""
from datetime import timedelta

from app.extensions import db
from app.models.course import Enrollment
from app.models.quiz import Question, QuestionBank, Quiz, QuizQuestion
from app.utils.clock import now
from tests.conftest import login


def test_end_to_end_quiz_lifecycle_and_export_via_test_client(client, world):
    inst = world["inst"]
    s1 = world["s1"]
    course = world["course"]

    # Enroll student in course
    db.session.add(Enrollment(course_id=course.course_id, student_id=s1.user_id))
    db.session.commit()

    # 1. Instructor creates question bank via HTTP API
    assert login(client, inst.email).status_code == 302
    r_bank = client.post("/question-banks/", json={"name": "Bonus Bank", "topic": "SE"})
    assert r_bank.status_code == 201
    bank_id = r_bank.get_json()["bank_id"]

    # 2. Seed a published quiz with a SINGLE_CHOICE question
    q = Question(
        bank_id=bank_id,
        type="SINGLE_CHOICE",
        text="Which pattern isolates DB queries?",
        options=["Repository", "Decorator"],
        correct_answer=["Repository"],
        points=10,
        topic="SE",
        difficulty="EASY",
        status="ACTIVE",
    )
    db.session.add(q)
    db.session.flush()

    t = now()
    quiz = Quiz(
        course_id=course.course_id,
        instructor_id=inst.user_id,
        title="Bonus Integration Quiz",
        duration_minutes=30,
        opens_at=t - timedelta(minutes=10),
        closes_at=t + timedelta(hours=1),
        status="PUBLISHED",
        grade_policy="BEST",
    )
    db.session.add(quiz)
    db.session.flush()

    qq = QuizQuestion(quiz_id=quiz.quiz_id, question_id=q.question_id, position=1)
    db.session.add(qq)
    db.session.commit()

    # 3. Student logs in, checks dashboard, starts attempt, saves answer, submits
    client.post("/logout")
    assert login(client, s1.email).status_code == 302
    assert client.get("/student/dashboard").status_code == 200

    r_start = client.post(
        f"/quizzes/{quiz.quiz_id}/start",
        headers={"Accept": "application/json"},
    )
    assert r_start.status_code in (200, 201)
    start_data = r_start.get_json()
    attempt_id = start_data.get("attempt_id") or start_data["attempt"]["attempt_id"]

    r_save = client.post(
        f"/attempts/{attempt_id}/answer",
        json={"quiz_question_id": qq.quiz_question_id, "selected_options": ["Repository"]},
    )
    assert r_save.status_code == 200

    r_submit = client.post(
        f"/attempts/{attempt_id}/submit",
        headers={"Accept": "application/json"},
    )
    assert r_submit.status_code == 200

    # 4. Instructor reviews statistics and exports grades in CSV and JSON (Adapter Pattern)
    client.post("/logout")
    assert login(client, inst.email).status_code == 302

    r_stats = client.get(f"/instructor/quizzes/{quiz.quiz_id}/statistics")
    assert r_stats.status_code == 200
    assert r_stats.get_json()["mean"] == 100.0

    r_csv = client.get(f"/instructor/quizzes/{quiz.quiz_id}/export?format=csv")
    assert r_csv.status_code == 200
    assert "text/csv" in r_csv.mimetype
    assert "100.0" in r_csv.get_data(as_text=True)

    r_json = client.get(f"/instructor/quizzes/{quiz.quiz_id}/export?format=json")
    assert r_json.status_code == 200
    assert "application/json" in r_json.mimetype
    exported = r_json.get_json()
    assert len(exported) == 1
    assert exported[0]["Score"] == 100.0

    r_bad = client.get(f"/instructor/quizzes/{quiz.quiz_id}/export?format=xml")
    assert r_bad.status_code == 400


def test_question_bank_crud_and_permissions_via_test_client(client, world):
    inst = world["inst"]

    # Unauthenticated requests -> 403
    assert client.get("/question-banks/").status_code == 403
    assert client.post("/question-banks/", json={"name": "Nope"}).status_code == 403
    assert client.get("/question-banks/1").status_code == 403
    assert client.put("/question-banks/1", json={"name": "X"}).status_code == 403
    assert client.patch("/question-banks/1/archive").status_code == 403
    assert client.get("/question-banks/page").status_code == 403

    assert login(client, inst.email).status_code == 302
    assert client.get("/question-banks/page").status_code == 200

    # Validation error on empty bank name
    assert client.post("/question-banks/", json={"name": ""}).status_code == 400

    # Create, list, fetch with filters, update, archive
    r_create = client.post("/question-banks/", json={"name": "Algorithms", "topic": "Graphs"})
    assert r_create.status_code == 201
    bank_id = r_create.get_json()["bank_id"]

    q = Question(
        bank_id=bank_id,
        type="TRUE_FALSE",
        text="BFS uses a queue?",
        options=["True", "False"],
        correct_answer=["True"],
        points=2,
        topic="Graphs",
        difficulty="EASY",
        status="ACTIVE",
    )
    db.session.add(q)
    db.session.commit()

    r_list = client.get("/question-banks/")
    assert r_list.status_code == 200
    assert any(b["bank_id"] == bank_id for b in r_list.get_json())

    r_get = client.get(f"/question-banks/{bank_id}?topic=Graphs&difficulty=EASY")
    assert r_get.status_code == 200
    assert len(r_get.get_json()["questions"]) == 1
    assert client.get("/question-banks/99999").status_code == 404

    assert client.put(f"/question-banks/{bank_id}", json={"name": "   "}).status_code == 400
    assert client.put(f"/question-banks/{bank_id}", json={"name": "Algorithms II", "topic": "Trees"}).status_code == 200
    assert client.put("/question-banks/99999", json={"name": "Missing"}).status_code == 404

    assert client.patch(f"/question-banks/{bank_id}/archive").status_code == 200
    assert client.patch("/question-banks/99999/archive").status_code == 404


def test_quiz_crud_lifecycle_via_test_client(client, world):
    inst = world["inst"]
    course = world["course"]

    # Unauthenticated requests -> 403
    assert client.get("/quizzes/create").status_code == 403
    assert client.get("/quizzes/").status_code == 403
    assert client.post("/quizzes/", json={}).status_code == 403
    assert client.get("/quizzes/1").status_code == 403
    assert client.put("/quizzes/1", json={}).status_code == 403
    assert client.patch("/quizzes/1/publish").status_code == 403
    assert client.patch("/quizzes/1/unpublish").status_code == 403
    assert client.delete("/quizzes/1").status_code == 403

    assert login(client, inst.email).status_code == 302
    assert client.get("/quizzes/create").status_code == 200

    bank = QuestionBank(name="Quiz Bank", topic="SE", instructor_id=inst.user_id)
    db.session.add(bank)
    db.session.flush()
    q = Question(
        bank_id=bank.bank_id,
        type="TRUE_FALSE",
        text="Flask uses Blueprints?",
        options=["True", "False"],
        correct_answer=["True"],
        points=5,
        topic="SE",
        difficulty="EASY",
        status="ACTIVE",
    )
    db.session.add(q)
    db.session.commit()

    t = now()
    payload = {
        "course_id": course.course_id,
        "title": "Draft Quiz 1",
        "description": "Integration test quiz",
        "duration_minutes": 25,
        "opens_at": (t + timedelta(hours=1)).isoformat(),
        "closes_at": (t + timedelta(hours=3)).isoformat(),
        "grade_policy": "BEST",
        "mode": "manual",
        "questions": [{"question_id": q.question_id, "points_override": 5}],
    }
    r_create = client.post("/quizzes/", json=payload)
    assert r_create.status_code == 201
    quiz_id = r_create.get_json()["quiz_id"]

    # Invalid mode & bad datetime
    bad_payload = dict(payload, mode="invalid_mode")
    assert client.post("/quizzes/", json=bad_payload).status_code == 400
    bad_date = dict(payload, opens_at="not-a-date")
    assert client.post("/quizzes/", json=bad_date).status_code == 400

    # List & Get quiz
    assert client.get("/quizzes/").status_code == 200
    r_get = client.get(f"/quizzes/{quiz_id}")
    assert r_get.status_code == 200
    assert r_get.get_json()["title"] == "Draft Quiz 1"
    assert client.get("/quizzes/99999").status_code == 404

    # Update draft quiz
    r_upd = client.put(
        f"/quizzes/{quiz_id}",
        json={
            "title": "Draft Quiz Updated",
            "duration_minutes": 30,
            "opens_at": (t + timedelta(hours=1)).isoformat(),
            "closes_at": (t + timedelta(hours=4)).isoformat(),
            "questions": [{"question_id": q.question_id}],
        },
    )
    assert r_upd.status_code == 200
    assert client.put("/quizzes/99999", json={"title": "Missing"}).status_code == 404

    # Publish -> cannot edit or delete while published -> unpublish -> delete
    assert client.patch(f"/quizzes/{quiz_id}/publish").status_code == 200
    assert client.put(f"/quizzes/{quiz_id}", json={"title": "Blocked"}).status_code == 400
    assert client.delete(f"/quizzes/{quiz_id}").status_code == 400
    assert client.patch(f"/quizzes/{quiz_id}/unpublish").status_code == 200
    assert client.delete(f"/quizzes/{quiz_id}").status_code == 200
    assert client.delete("/quizzes/99999").status_code == 404
