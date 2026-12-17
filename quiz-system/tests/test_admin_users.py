"""FR-03 (UC-05, A-3): administrator account functions, all audited."""
from datetime import timedelta
from app.extensions import db
from app.models import AuditRecord, Enrollment, Instructor, Quiz, QuizAttempt, User
from app.utils.clock import now
from conftest import login, make_user
from app.models import Student


def as_admin(client):
    login(client, "admin@t.test")


def test_only_admin_can_open_user_and_quiz_management(client, world):
    for email in ("s1@t.test", "inst@t.test"):
        login(client, email)
        for url in ("/admin/users", "/admin/quizzes"):
            assert client.get(url).status_code == 403
        client.post("/logout")
    assert client.post("/admin/users/1/status", data={"status": "DEACTIVATED"}).status_code == 302  # anonymous -> login


def test_user_list_and_filters(client, world):
    as_admin(client)
    html = client.get("/admin/users").data.decode()
    assert "s1@t.test" in html and "inst@t.test" in html
    html = client.get("/admin/users?role=INSTRUCTOR").data.decode()
    assert "inst@t.test" in html and "s1@t.test" not in html
    assert "s2@t.test" in client.get("/admin/users?q=1002").data.decode()


def test_create_instructor(client, world):
    as_admin(client)
    r = client.post("/admin/users/create-instructor",
                    data={"full_name": "New Inst", "email": "NEWINST@t.test", "password": "LongPass#123"})
    assert r.status_code == 302
    u = User.query.filter_by(email="newinst@t.test").first()
    assert u.role == "INSTRUCTOR" and u.check_password("LongPass#123")
    assert AuditRecord.query.filter_by(action="INSTRUCTOR_CREATED").count() == 1
    client.post("/logout")
    assert login(client, "newinst@t.test", "LongPass#123").location.endswith("/instructor/dashboard")


def test_create_instructor_validation(client, world):
    as_admin(client)
    base = {"full_name": "X", "email": "x@t.test", "password": "LongPass#123"}
    for change in ({"full_name": " "}, {"email": "not-an-email"}, {"password": "short"}, {"email": "INST@t.test"}):
        client.post("/admin/users/create-instructor", data={**base, **change})
    assert User.query.filter_by(email="x@t.test").count() == 0
    assert AuditRecord.query.filter_by(action="INSTRUCTOR_CREATED").count() == 0


def test_change_role_student_to_instructor(client, world):
    as_admin(client)
    uid = world["s2"].user_id
    client.post(f"/admin/users/{uid}/role", data={"role": "INSTRUCTOR"})
    assert db.session.get(User, uid).role == "INSTRUCTOR"
    assert isinstance(db.session.get(User, uid), Instructor)
    entry = AuditRecord.query.filter_by(action="ROLE_CHANGED").one()
    assert entry.details == {"from": "STUDENT", "to": "INSTRUCTOR"}


def test_role_change_blocked_for_instructor_owning_course_and_student_with_attempts(client, world):
    as_admin(client)
    client.post(f"/admin/users/{world['inst'].user_id}/role", data={"role": "STUDENT"})
    assert db.session.get(User, world["inst"].user_id).role == "INSTRUCTOR"   # owns the course
    q = Quiz(course_id=world["course"].course_id, instructor_id=world["inst"].user_id, title="Q",
             duration_minutes=10, opens_at=now(), closes_at=now() + timedelta(days=1), status="PUBLISHED")
    db.session.add(q); db.session.commit()
    db.session.add(QuizAttempt(quiz_id=q.quiz_id, student_id=world["s1"].user_id, attempt_number=1,
                               deadline_at=now(), status="SUBMITTED"))
    db.session.commit()
    client.post(f"/admin/users/{world['s1'].user_id}/role", data={"role": "INSTRUCTOR"})
    assert db.session.get(User, world["s1"].user_id).role == "STUDENT"


def test_invalid_role_and_own_role_refused(client, world):
    as_admin(client)
    client.post(f"/admin/users/{world['s2'].user_id}/role", data={"role": "KING"})
    assert db.session.get(User, world["s2"].user_id).role == "STUDENT"
    client.post(f"/admin/users/{world['admin'].user_id}/role", data={"role": "STUDENT"})
    assert db.session.get(User, world["admin"].user_id).role == "ADMIN"


def test_deactivate_blocks_login_and_active_session_then_reactivate(app, world):
    admin, student = app.test_client(), app.test_client()
    login(admin, "admin@t.test")
    login(student, "s1@t.test")
    admin.post(f"/admin/users/{world['s1'].user_id}/status", data={"status": "DEACTIVATED"})
    assert student.get("/student/dashboard").status_code == 302          # live session is dead
    assert login(app.test_client(), "s1@t.test").status_code == 401
    admin.post(f"/admin/users/{world['s1'].user_id}/status", data={"status": "ACTIVE"})
    assert login(app.test_client(), "s1@t.test").status_code == 302
    actions = [a.action for a in AuditRecord.query.filter(AuditRecord.action.like("ACCOUNT_%")).all()]
    assert "ACCOUNT_DEACTIVATED" in actions and "ACCOUNT_ACTIVATED" in actions


def test_admin_cannot_deactivate_or_delete_self(client, world):
    as_admin(client)
    uid = world["admin"].user_id
    client.post(f"/admin/users/{uid}/status", data={"status": "DEACTIVATED"})
    client.post(f"/admin/users/{uid}/delete")
    assert db.session.get(User, uid) is not None and db.session.get(User, uid).account_status == "ACTIVE"


def test_delete_clean_account_ok_but_account_with_history_refused(client, world):
    spare = make_user(Student, "spare@t.test", "Spare", "5555")
    as_admin(client)
    client.post(f"/admin/users/{spare.user_id}/delete")
    assert User.query.filter_by(email="spare@t.test").first() is None
    assert AuditRecord.query.filter_by(action="ACCOUNT_DELETED").count() == 1
    db.session.add(Enrollment(course_id=world["course"].course_id, student_id=world["s1"].user_id))
    db.session.commit()
    client.post(f"/admin/users/{world['s1'].user_id}/delete")             # has history -> refused
    client.post(f"/admin/users/{world['inst'].user_id}/delete")           # owns a course -> refused
    assert db.session.get(User, world["s1"].user_id) is not None
    assert db.session.get(User, world["inst"].user_id) is not None


def test_reassign_quiz(client, world):
    q = Quiz(course_id=world["course"].course_id, instructor_id=world["inst"].user_id, title="Q",
             duration_minutes=10, opens_at=now(), closes_at=now() + timedelta(days=1), status="DRAFT")
    db.session.add(q); db.session.commit()
    as_admin(client)
    assert b"Q" in client.get("/admin/quizzes").data
    client.post(f"/admin/quizzes/{q.quiz_id}/reassign", data={"instructor_id": world["inst2"].user_id})
    assert db.session.get(Quiz, q.quiz_id).instructor_id == world["inst2"].user_id
    entry = AuditRecord.query.filter_by(action="QUIZ_REASSIGNED").one()
    assert entry.details == {"from": world["inst"].user_id, "to": world["inst2"].user_id}


def test_reassign_to_non_instructor_or_deactivated_refused(client, world):
    q = Quiz(course_id=world["course"].course_id, instructor_id=world["inst"].user_id, title="Q",
             duration_minutes=10, opens_at=now(), closes_at=now() + timedelta(days=1), status="DRAFT")
    db.session.add(q); db.session.commit()
    world["inst2"].account_status = "DEACTIVATED"; db.session.commit()
    as_admin(client)
    client.post(f"/admin/quizzes/{q.quiz_id}/reassign", data={"instructor_id": world["s1"].user_id})
    client.post(f"/admin/quizzes/{q.quiz_id}/reassign", data={"instructor_id": world["inst2"].user_id})
    assert db.session.get(Quiz, q.quiz_id).instructor_id == world["inst"].user_id
    assert client.post("/admin/quizzes/999/reassign", data={"instructor_id": 1}).status_code == 404


def test_admin_has_no_grade_or_attempt_authority(client, world):
    """A-3: the administrator cannot authorize attempts or release grades (no such admin routes)."""
    as_admin(client)
    rules = [str(r) for r in client.application.url_map.iter_rules() if str(r).startswith("/admin")]
    assert not any("authoriz" in r or "release" in r or "grade" in r for r in rules)
