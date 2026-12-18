"""
Integration tests for FR-11, FR-12, FR-13, FR-14, and FR-15 (Person C)
running on the unified Flask + SQLAlchemy MVC application.
"""

from datetime import timedelta

from app.controllers.attempt_controller import auto_submit_expired_attempts
from app.extensions import db
from app.models import (
    AttemptAuthorization,
    Enrollment,
    Grade,
    Question,
    QuestionBank,
    Quiz,
    QuizAttempt,
    QuizQuestion,
)
from app.utils.clock import now
from tests.conftest import login


def _create_published_quiz_with_questions(world, opens_delta_hours=-1, closes_delta_hours=5):
    inst = world["inst"]
    course = world["course"]
    s1 = world["s1"]
    if not course.is_enrolled(s1.user_id):
        db.session.add(Enrollment(course_id=course.course_id, student_id=s1.user_id))

    bank = QuestionBank(name="SE Bank", topic="MVC", instructor_id=inst.user_id)
    db.session.add(bank)
    db.session.flush()

    q1 = Question(
        bank_id=bank.bank_id,
        text="Single choice?",
        type="SINGLE_CHOICE",
        options=["Singleton", "Factory"],
        correct_answer=["Singleton"],
        points=2,
        difficulty="EASY",
    )
    q2 = Question(
        bank_id=bank.bank_id,
        text="Multiple select?",
        type="MULTIPLE_SELECT",
        options=["Model", "View", "Controller", "Compiler"],
        correct_answer=["Model", "View", "Controller"],
        points=3,
        difficulty="MEDIUM",
    )
    q3 = Question(
        bank_id=bank.bank_id,
        text="True or False?",
        type="TRUE_FALSE",
        options=["True", "False"],
        correct_answer=["False"],
        points=1,
        difficulty="EASY",
    )
    db.session.add_all([q1, q2, q3])
    db.session.flush()

    ts = now()
    quiz = Quiz(
        course_id=course.course_id,
        instructor_id=inst.user_id,
        title="Integrated Midterm Quiz",
        duration_minutes=30,
        opens_at=ts + timedelta(hours=opens_delta_hours),
        closes_at=ts + timedelta(hours=closes_delta_hours),
        status="PUBLISHED",
    )
    db.session.add(quiz)
    db.session.flush()

    qq1 = QuizQuestion(quiz_id=quiz.quiz_id, question_id=q1.question_id, position=1)
    qq2 = QuizQuestion(quiz_id=quiz.quiz_id, question_id=q2.question_id, position=2)
    qq3 = QuizQuestion(quiz_id=quiz.quiz_id, question_id=q3.question_id, position=3)
    db.session.add_all([qq1, qq2, qq3])
    db.session.commit()
    return quiz, [qq1, qq2, qq3]


def test_start_resume_autosave_submit_and_auto_grade(client, world):
    quiz, [qq1, qq2, qq3] = _create_published_quiz_with_questions(world)
    login(client, world["s1"].email)

    # FR-11: Start Attempt 1
    start = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert start.status_code == 201
    data = start.get_json()
    attempt_id = data["attempt"]["attempt_id"]
    deadline = data["attempt"]["deadline_at"]
    assert all("correct_answer" not in q for q in data["questions"])

    # Verify questions are locked once attempt starts (SDD Table 5)
    assert all(q.is_locked for q in Question.query.all())

    # FR-12: Autosave answers (q1 + q2 right = 5/6 = 83.33%)
    r1 = client.post(
        f"/attempts/{attempt_id}/answer",
        json={"quiz_question_id": qq1.quiz_question_id, "selected_options": ["Singleton"]},
    )
    assert r1.status_code == 200 and r1.get_json()["message"] == "Saved"

    r2 = client.post(
        f"/attempts/{attempt_id}/answer",
        json={
            "quiz_question_id": qq2.quiz_question_id,
            "selected_options": ["Model", "View", "Controller"],
        },
    )
    assert r2.status_code == 200

    # FR-11: Resume keeps original deadline & saved answers
    resume = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert resume.status_code == 200
    assert resume.get_json()["attempt"]["deadline_at"] == deadline
    assert resume.get_json()["questions"][0]["saved_options"] == ["Singleton"]

    # FR-13 & NFR-01: Submit once + double-submit guard
    s1 = client.post(f"/attempts/{attempt_id}/submit", json={})
    assert s1.status_code == 200 and s1.get_json()["already_submitted"] is False

    s2 = client.post(f"/attempts/{attempt_id}/submit", json={})
    assert s2.status_code == 200 and s2.get_json()["already_submitted"] is True

    # FR-12: Editing after submit returns 409
    after = client.post(
        f"/attempts/{attempt_id}/answer",
        json={"quiz_question_id": qq3.quiz_question_id, "selected_options": ["False"]},
    )
    assert after.status_code == 409

    # FR-14: Immutable Grade stored accurately
    grade = Grade.query.filter_by(attempt_id=attempt_id).first()
    assert grade is not None
    assert float(grade.total_score) == 5.0
    assert float(grade.max_score) == 6.0
    assert float(grade.percentage) == 83.33


def test_rule_a_blocks_second_attempt_and_rule_b_allows_authorized(client, world):
    quiz, _ = _create_published_quiz_with_questions(world)
    login(client, world["s1"].email)

    a1 = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    ).get_json()["attempt"]["attempt_id"]
    assert client.post(f"/attempts/{a1}/submit", json={}).status_code == 200

    # FR-15: 2nd attempt denied
    denied = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert denied.status_code == 403
    assert "Attempt already used" in denied.get_json()["error"]

    # Grant UNUSED authorization
    db.session.add(
        AttemptAuthorization(
            quiz_id=quiz.quiz_id,
            student_id=world["s1"].user_id,
            instructor_id=world["inst"].user_id,
            reason="Medical excuse",
            status="UNUSED",
        )
    )
    db.session.commit()

    allowed = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert allowed.status_code == 201
    assert allowed.get_json()["attempt"]["attempt_number"] == 2


def test_auto_submit_expired_attempts_and_a8_extended_expiry(client, world):
    quiz, [qq1, _, _] = _create_published_quiz_with_questions(world)
    login(client, world["s1"].email)

    a1 = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    ).get_json()["attempt"]["attempt_id"]
    client.post(
        f"/attempts/{a1}/answer",
        json={"quiz_question_id": qq1.quiz_question_id, "selected_options": ["Singleton"]},
    )

    processed = auto_submit_expired_attempts(current=now() + timedelta(hours=2))
    assert processed == 1
    att = db.session.get(QuizAttempt, a1)
    assert att.status == "AUTO_SUBMITTED"
    assert att.submitted_at == att.deadline_at

    # SRS A-8: Close quiz, grant authorization with future expires_at -> still allowed
    quiz.closes_at = now() - timedelta(minutes=5)
    db.session.add(
        AttemptAuthorization(
            quiz_id=quiz.quiz_id,
            student_id=world["s1"].user_id,
            instructor_id=world["inst"].user_id,
            reason="Extended retake",
            expires_at=now() + timedelta(hours=2),
            status="UNUSED",
        )
    )
    db.session.commit()

    res = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert res.status_code == 201
    assert res.get_json()["attempt"]["attempt_number"] == 2


def test_take_quiz_html_page_renders(client, world):
    quiz, _ = _create_published_quiz_with_questions(world)
    login(client, world["s1"].email)

    start = client.post(f"/quizzes/{quiz.quiz_id}/start", follow_redirects=True)
    assert start.status_code == 200
    html = start.get_data(as_text=True)
    assert "Time Remaining" in html
    assert "Question navigator" in html
    assert "Confirm &amp; submit" in html
    assert "quiz_take.js" in html


def test_nfr01_and_nfr03_client_script_guards(client):
    js_res = client.get("/static/js/quiz_take.js")
    assert js_res.status_code == 200
    js = js_res.get_data(as_text=True)
    # NFR-01: single-flight submission lock & immediate disable
    assert "isSubmitting" in js
    assert "setInputsDisabled(true)" in js
    assert 'aria-busy' in js
    # NFR-03: graceful error handling via toast notifications without crashes
    assert "showToast" in js
    assert "Network connection lost, please try again." in js
    assert "safeParseJson" in js
