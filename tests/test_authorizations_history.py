"""
Tests for FR-16 (Instructor-Authorized Additional Attempt) and
FR-17 (Attempt History, Derived Grades, and Finalized Row Immutability) — Person C.
"""

from datetime import timedelta
from decimal import Decimal
import pytest

from app.extensions import db
from app.models import (
    Answer,
    AttemptAuthorization,
    AuditRecord,
    Enrollment,
    Grade,
    Question,
    QuestionBank,
    Quiz,
    QuizAttempt,
    QuizQuestion,
)
from app.models.attempt import (
    ImmutableRecordError,
    attempt_history,
    best_grade,
    first_grade,
    latest_grade,
    official_grade,
)
from app.utils.clock import now
from tests.conftest import login


def _setup_quiz(world, enroll_s2=False):
    inst = world["inst"]
    course = world["course"]
    s1 = world["s1"]
    s2 = world["s2"]

    if not course.is_enrolled(s1.user_id):
        db.session.add(Enrollment(course_id=course.course_id, student_id=s1.user_id))
    if enroll_s2 and not course.is_enrolled(s2.user_id):
        db.session.add(Enrollment(course_id=course.course_id, student_id=s2.user_id))

    bank = QuestionBank(name="History Bank", topic="SE", instructor_id=inst.user_id)
    db.session.add(bank)
    db.session.flush()

    q1 = Question(
        bank_id=bank.bank_id,
        text="Q1?",
        type="SINGLE_CHOICE",
        options=["A", "B"],
        correct_answer=["A"],
        points=2,
        difficulty="EASY",
    )
    q2 = Question(
        bank_id=bank.bank_id,
        text="Q2?",
        type="SINGLE_CHOICE",
        options=["X", "Y"],
        correct_answer=["X"],
        points=4,
        difficulty="MEDIUM",
    )
    db.session.add_all([q1, q2])
    db.session.flush()

    ts = now()
    quiz = Quiz(
        course_id=course.course_id,
        instructor_id=inst.user_id,
        title="FR-16/17 Quiz",
        duration_minutes=30,
        opens_at=ts - timedelta(hours=1),
        closes_at=ts + timedelta(hours=5),
        status="PUBLISHED",
        grade_policy="FIRST",
    )
    db.session.add(quiz)
    db.session.flush()

    qq1 = QuizQuestion(quiz_id=quiz.quiz_id, question_id=q1.question_id, position=1)
    qq2 = QuizQuestion(quiz_id=quiz.quiz_id, question_id=q2.question_id, position=2)
    db.session.add_all([qq1, qq2])
    db.session.commit()
    return quiz, [qq1, qq2]


def _switch_user(client, email):
    client.post("/logout")
    return login(client, email)


def _take_and_submit(client, student_email, quiz_id, answers_map):
    _switch_user(client, student_email)
    start = client.post(
        f"/quizzes/{quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert start.status_code == 201
    attempt_id = start.get_json()["attempt"]["attempt_id"]
    for qq_id, selected in answers_map.items():
        r = client.post(
            f"/attempts/{attempt_id}/answer",
            json={"quiz_question_id": qq_id, "selected_options": selected},
        )
        assert r.status_code == 200
    sub = client.post(f"/attempts/{attempt_id}/submit", json={})
    assert sub.status_code == 200
    return attempt_id


def test_grant_authorization_and_consume_extra_attempt(client, world):
    quiz, [qq1, qq2] = _setup_quiz(world)
    s1 = world["s1"]

    # Attempt 1
    _take_and_submit(client, s1.email, quiz.quiz_id, {qq1.quiz_question_id: ["A"]})

    # Second attempt denied without authorization
    denied = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert denied.status_code == 403

    # Responsible instructor grants extra attempt
    _switch_user(client, world["inst"].email)
    grant = client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Internet outage during attempt 1"},
    )
    assert grant.status_code == 201
    auth_data = grant.get_json()["authorization"]
    assert auth_data["status"] == "UNUSED"
    assert auth_data["reason"] == "Internet outage during attempt 1"
    assert AuditRecord.query.filter_by(action="ATTEMPT_AUTHORIZED").count() == 1

    # Listing authorizations works for owner
    listing = client.get(f"/quizzes/{quiz.quiz_id}/authorizations")
    assert listing.status_code == 200
    assert len(listing.get_json()["authorizations"]) == 1

    # Student starts Attempt 2 -> consumes authorization
    _switch_user(client, s1.email)
    a2 = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert a2.status_code == 201
    assert a2.get_json()["attempt"]["attempt_number"] == 2
    assert a2.get_json()["attempt"]["authorization_id"] == auth_data["authorization_id"]

    auth_row = db.session.get(AttemptAuthorization, auth_data["authorization_id"])
    assert auth_row.status == "USED"
    assert auth_row.consumed_at is not None

    # Submit Attempt 2 -> Attempt 3 is blocked again
    client.post(f"/attempts/{a2.get_json()['attempt']['attempt_id']}/submit", json={})
    denied3 = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    )
    assert denied3.status_code == 403


def test_authorization_access_control_and_validation(client, world):
    quiz, _ = _setup_quiz(world, enroll_s2=False)
    s1, s2 = world["s1"], world["s2"]

    # Student cannot grant (SRS A-3)
    _switch_user(client, s1.email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Self grant"},
    ).status_code == 403

    # Admin cannot grant (SRS A-3)
    _switch_user(client, world["admin"].email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Admin override"},
    ).status_code == 403

    # Non-owner instructor cannot grant
    _switch_user(client, world["inst2"].email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Other instructor"},
    ).status_code == 403

    # Owner validations
    _switch_user(client, world["inst"].email)
    # Missing reason
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "   "},
    ).status_code == 400
    # Unenrolled student
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s2.user_id, "reason": "Not enrolled"},
    ).status_code == 400
    # Past expires_at
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={
            "student_id": s1.user_id,
            "reason": "Expired",
            "expires_at": (now() - timedelta(minutes=10)).isoformat(),
        },
    ).status_code == 400

    # Student has active IN_PROGRESS attempt -> cannot grant until finalized
    _switch_user(client, s1.email)
    a1 = client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    ).get_json()["attempt"]["attempt_id"]

    _switch_user(client, world["inst"].email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "While in progress"},
    ).status_code == 409

    # Finalize Attempt 1 -> grant succeeds, stacking a second UNUSED fails (409)
    _switch_user(client, s1.email)
    client.post(f"/attempts/{a1}/submit", json={})

    _switch_user(client, world["inst"].email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Valid grant"},
    ).status_code == 201
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Duplicate grant"},
    ).status_code == 409


def test_revoke_unused_authorization_and_prevent_delete(client, world):
    quiz, [qq1, _] = _setup_quiz(world)
    s1 = world["s1"]

    _take_and_submit(client, s1.email, quiz.quiz_id, {qq1.quiz_question_id: ["A"]})

    _switch_user(client, world["inst"].email)
    auth_id = client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Granted by mistake"},
    ).get_json()["authorization"]["authorization_id"]

    # Non-owner cannot revoke
    _switch_user(client, world["inst2"].email)
    assert client.post(
        f"/authorizations/{auth_id}/revoke", headers={"Accept": "application/json"}
    ).status_code == 403

    # Owner revokes UNUSED authorization
    _switch_user(client, world["inst"].email)
    rev = client.post(
        f"/authorizations/{auth_id}/revoke", headers={"Accept": "application/json"}
    )
    assert rev.status_code == 200
    assert rev.get_json()["authorization"]["status"] == "REVOKED"
    assert AuditRecord.query.filter_by(action="ATTEMPT_AUTHORIZATION_REVOKED").count() == 1

    # Revoking again returns 409
    assert client.post(
        f"/authorizations/{auth_id}/revoke", headers={"Accept": "application/json"}
    ).status_code == 409

    # Student cannot use revoked authorization
    _switch_user(client, s1.email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/start", headers={"Accept": "application/json"}
    ).status_code == 403

    # FR-16: Deleting an authorization is blocked by ORM listener
    auth_obj = db.session.get(AttemptAuthorization, auth_id)
    db.session.delete(auth_obj)
    with pytest.raises(ImmutableRecordError):
        db.session.commit()
    db.session.rollback()


def test_attempt_history_and_derived_grade_policies(client, world):
    quiz, [qq1, qq2] = _setup_quiz(world)
    s1 = world["s1"]

    # Attempt 1: 2/6 (Q1 right, Q2 wrong)
    a1 = _take_and_submit(
        client, s1.email, quiz.quiz_id, {qq1.quiz_question_id: ["A"], qq2.quiz_question_id: ["Y"]}
    )

    # Grant & take Attempt 2: 6/6 (both right)
    _switch_user(client, world["inst"].email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Retake 1"},
    ).status_code == 201
    a2 = _take_and_submit(
        client, s1.email, quiz.quiz_id, {qq1.quiz_question_id: ["A"], qq2.quiz_question_id: ["X"]}
    )

    # Grant & take Attempt 3: 4/6 (Q1 wrong, Q2 right)
    _switch_user(client, world["inst"].email)
    assert client.post(
        f"/quizzes/{quiz.quiz_id}/authorizations",
        json={"student_id": s1.user_id, "reason": "Retake 2"},
    ).status_code == 201
    a3 = _take_and_submit(
        client, s1.email, quiz.quiz_id, {qq1.quiz_question_id: ["B"], qq2.quiz_question_id: ["X"]}
    )

    # Verify all 3 attempts & grades are preserved untouched
    hist = attempt_history(quiz.quiz_id, s1.user_id)
    assert [a.attempt_id for a in hist] == [a1, a2, a3]

    g_first = first_grade(quiz.quiz_id, s1.user_id)
    g_latest = latest_grade(quiz.quiz_id, s1.user_id)
    g_best = best_grade(quiz.quiz_id, s1.user_id)

    assert float(g_first.total_score) == 2.0
    assert float(g_latest.total_score) == 4.0
    assert float(g_best.total_score) == 6.0

    # Policy switching derives official grade without mutating any Grade row
    quiz.grade_policy = "FIRST"
    db.session.commit()
    assert official_grade(quiz, s1.user_id).grade_id == g_first.grade_id
    assert Grade.official_grade(quiz.quiz_id, s1.user_id).grade_id == g_first.grade_id

    quiz.grade_policy = "LATEST"
    db.session.commit()
    assert official_grade(quiz, s1.user_id).grade_id == g_latest.grade_id

    quiz.grade_policy = "BEST"
    db.session.commit()
    assert official_grade(quiz, s1.user_id).grade_id == g_best.grade_id

    # History endpoint returns all attempts and derived grades for owner
    _switch_user(client, world["inst"].email)
    res = client.get(f"/quizzes/{quiz.quiz_id}/students/{s1.user_id}/history")
    assert res.status_code == 200
    payload = res.get_json()
    assert len(payload["attempts"]) == 3
    assert payload["first_grade"]["total_score"] == 2.0
    assert payload["latest_grade"]["total_score"] == 4.0
    assert payload["best_grade"]["total_score"] == 6.0
    assert payload["official_grade"]["total_score"] == 6.0


def test_finalized_rows_cannot_be_updated_or_deleted(client, world):
    quiz, [qq1, _] = _setup_quiz(world)
    s1 = world["s1"]

    attempt_id = _take_and_submit(
        client, s1.email, quiz.quiz_id, {qq1.quiz_question_id: ["A"]}
    )

    # 1. Grade update blocked
    grade = Grade.query.filter_by(attempt_id=attempt_id).first()
    grade.total_score = Decimal("99.00")
    with pytest.raises(ImmutableRecordError):
        db.session.commit()
    db.session.rollback()

    # 2. Grade delete blocked
    grade = Grade.query.filter_by(attempt_id=attempt_id).first()
    db.session.delete(grade)
    with pytest.raises(ImmutableRecordError):
        db.session.commit()
    db.session.rollback()

    # 3. Finalized QuizAttempt update blocked
    attempt = db.session.get(QuizAttempt, attempt_id)
    attempt.status = "IN_PROGRESS"
    with pytest.raises(ImmutableRecordError):
        db.session.commit()
    db.session.rollback()

    # 4. Finalized QuizAttempt delete blocked
    attempt = db.session.get(QuizAttempt, attempt_id)
    db.session.delete(attempt)
    with pytest.raises(ImmutableRecordError):
        db.session.commit()
    db.session.rollback()

    # 5. Graded Answer update & delete blocked
    ans = Answer.query.filter_by(attempt_id=attempt_id).first()
    ans.selected_options = ["B"]
    with pytest.raises(ImmutableRecordError):
        db.session.commit()
    db.session.rollback()

    ans = Answer.query.filter_by(attempt_id=attempt_id).first()
    db.session.delete(ans)
    with pytest.raises(ImmutableRecordError):
        db.session.commit()
    db.session.rollback()
