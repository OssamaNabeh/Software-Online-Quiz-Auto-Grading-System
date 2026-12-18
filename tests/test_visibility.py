"""
Tests for FR-19 (Result Visibility Control: Release / Hide, cutoff semantics,
per-student vs quiz-wide visibility, and RBAC) — Person C.
"""

from datetime import timedelta

from app.extensions import db
from app.models import (
    AuditRecord,
    Enrollment,
    Grade,
    Question,
    QuestionBank,
    Quiz,
    QuizQuestion,
    ResultVisibilitySetting,
)
from app.utils.clock import now
from tests.conftest import login


def _switch_user(client, email):
    client.post("/logout")
    return login(client, email)


def _setup_graded_quiz_for_two_students(client, world):
    inst = world["inst"]
    course = world["course"]
    s1, s2 = world["s1"], world["s2"]

    for s in (s1, s2):
        if not course.is_enrolled(s.user_id):
            db.session.add(Enrollment(course_id=course.course_id, student_id=s.user_id))

    bank = QuestionBank(name="Visibility Bank", topic="SE", instructor_id=inst.user_id)
    db.session.add(bank)
    db.session.flush()

    q1 = Question(
        bank_id=bank.bank_id,
        text="Visibility Q?",
        type="SINGLE_CHOICE",
        options=["True", "False"],
        correct_answer=["True"],
        points=5,
        difficulty="EASY",
    )
    db.session.add(q1)
    db.session.flush()

    ts = now()
    quiz = Quiz(
        course_id=course.course_id,
        instructor_id=inst.user_id,
        title="Visibility Test Quiz",
        duration_minutes=20,
        opens_at=ts - timedelta(hours=1),
        closes_at=ts + timedelta(hours=5),
        status="PUBLISHED",
    )
    db.session.add(quiz)
    db.session.flush()

    qq1 = QuizQuestion(quiz_id=quiz.quiz_id, question_id=q1.question_id, position=1)
    db.session.add(qq1)
    db.session.commit()

    grades = {}
    for student, ans in ((s1, ["True"]), (s2, ["False"])):
        _switch_user(client, student.email)
        a_id = client.post(
            f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
        ).get_json()["attempt"]["attempt_id"]
        client.post(
            f"/attempts/{a_id}/answer",
            json={"quiz_question_id": qq1.quiz_question_id, "selected_options": ans},
        )
        client.post(f"/attempts/{a_id}/submit", json={})
        grades[student.user_id] = Grade.query.filter_by(attempt_id=a_id).first()

    return quiz, qq1, grades[s1.user_id], grades[s2.user_id]


def test_hidden_by_default_then_release_all_and_hide(client, world):
    quiz, _, g1, g2 = _setup_graded_quiz_for_two_students(client, world)

    # FR-19: Grades are hidden by default
    assert ResultVisibilitySetting.is_released(g1) is False
    assert ResultVisibilitySetting.is_released(g2) is False
    assert ResultVisibilitySetting.shows_answer_feedback(g1) is False

    # Release quiz-wide with feedback enabled
    _switch_user(client, world["inst"].email)
    rel = client.post(
        f"/quizzes/{quiz.quiz_id}/results/release",
        json={"show_answer_feedback": True},
    )
    assert rel.status_code == 201
    assert rel.get_json()["visibility"]["state"] == "RELEASED"
    assert rel.get_json()["visibility"]["student_id"] is None
    assert AuditRecord.query.filter_by(action="RESULTS_RELEASED").count() == 1

    assert ResultVisibilitySetting.is_released(g1) is True
    assert ResultVisibilitySetting.is_released(g2) is True
    assert ResultVisibilitySetting.shows_answer_feedback(g1) is True

    # Hide quiz-wide -> grades become hidden again without altering scores
    orig_score = float(g1.total_score)
    hide = client.post(f"/quizzes/{quiz.quiz_id}/results/hide", json={})
    assert hide.status_code == 201
    assert hide.get_json()["visibility"]["state"] == "HIDDEN"
    assert AuditRecord.query.filter_by(action="RESULTS_HIDDEN").count() == 1

    assert ResultVisibilitySetting.is_released(g1) is False
    assert ResultVisibilitySetting.is_released(g2) is False
    assert float(db.session.get(Grade, g1.grade_id).total_score) == orig_score


def test_per_student_release_and_hide_isolation(client, world):
    quiz, _, g1, g2 = _setup_graded_quiz_for_two_students(client, world)
    s1 = world["s1"]

    _switch_user(client, world["inst"].email)

    # Release only for s1
    r1 = client.post(
        f"/quizzes/{quiz.quiz_id}/visibility",
        json={"state": "RELEASED", "student_id": s1.user_id, "show_answer_feedback": False},
    )
    assert r1.status_code == 201
    assert ResultVisibilitySetting.is_released(g1) is True
    assert ResultVisibilitySetting.shows_answer_feedback(g1) is False
    assert ResultVisibilitySetting.is_released(g2) is False

    # Release for all -> both visible
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/results/release", json={}
    ).status_code == 201
    assert ResultVisibilitySetting.is_released(g1) is True
    assert ResultVisibilitySetting.is_released(g2) is True

    # Hide only for s1 -> s1 hidden, s2 remains visible
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/results/hide", json={"student_id": s1.user_id}
    ).status_code == 201
    assert ResultVisibilitySetting.is_released(g1) is False
    assert ResultVisibilitySetting.is_released(g2) is True


def test_release_cutoff_hides_later_extra_attempt_until_released_again(client, world):
    quiz, qq1, g1, _ = _setup_graded_quiz_for_two_students(client, world)
    s1 = world["s1"]

    _switch_user(client, world["inst"].email)
    # Release at T1 (covers g1)
    rel1 = client.post(f"/quizzes/{quiz.quiz_id}/results/release", json={})
    assert rel1.status_code == 201
    assert ResultVisibilitySetting.is_released(g1) is True

    # Shift the first release cutoff slightly earlier so Attempt 2 finalized_at is strictly later
    first_setting = db.session.get(
        ResultVisibilitySetting, rel1.get_json()["visibility"]["setting_id"]
    )
    first_setting.covers_grades_finalized_through = g1.finalized_at
    first_setting.released_at = g1.finalized_at
    db.session.commit()

    # Grant extra attempt to s1 and complete Attempt 2 (finalized_at > cutoff)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Retake"},
    ).status_code == 201

    _switch_user(client, s1.email)
    a2 = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    ).get_json()["attempt"]["attempt_id"]
    client.post(
        f"/attempts/{a2}/answer",
        json={"quiz_question_id": qq1.quiz_question_id, "selected_options": ["False"]},
    )
    client.post(f"/attempts/{a2}/submit", json={})
    g2 = Grade.query.filter_by(attempt_id=a2).first()
    assert g2.finalized_at > first_setting.covers_grades_finalized_through

    # FR-19: Attempt 1 remains released, Attempt 2 stays HIDDEN until a new release covers it
    assert ResultVisibilitySetting.is_released(g1) is True
    assert ResultVisibilitySetting.is_released(g2) is False

    # Instructor releases again -> now Attempt 2 is also released
    _switch_user(client, world["inst"].email)
    rel2 = client.post(
        f"/quizzes/{quiz.quiz_id}/results/release",
        json={"student_id": s1.user_id},
    )
    assert rel2.status_code == 201
    assert ResultVisibilitySetting.is_released(g1) is True
    assert ResultVisibilitySetting.is_released(g2) is True


def test_visibility_rbac_and_validation(client, world):
    quiz, _, _, _ = _setup_graded_quiz_for_two_students(client, world)

    # Student blocked
    _switch_user(client, world["s1"].email)
    assert client.post(f"/quizzes/{quiz.quiz_id}/results/release", json={}).status_code == 403

    # Admin blocked (cannot release/hide grades)
    _switch_user(client, world["admin"].email)
    assert client.post(f"/quizzes/{quiz.quiz_id}/results/release", json={}).status_code == 403

    # Non-owner instructor blocked
    _switch_user(client, world["inst2"].email)
    assert client.post(f"/quizzes/{quiz.quiz_id}/results/release", json={}).status_code == 403
    assert client.get(f"/quizzes/{quiz.quiz_id}/visibility").status_code == 403

    # Owner validation
    _switch_user(client, world["inst"].email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/visibility", json={"state": "INVALID"}
    ).status_code == 400

    assert client.post(f"/quizzes/{quiz.quiz_id}/results/release", json={}).status_code == 201
    hist = client.get(f"/quizzes/{quiz.quiz_id}/visibility")
    assert hist.status_code == 200
    assert len(hist.get_json()["settings"]) == 1
