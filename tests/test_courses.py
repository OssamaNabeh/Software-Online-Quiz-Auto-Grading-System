"""FR-04 Course and Enrollment Management."""
from app.extensions import db
from app.models import Course, Enrollment, Quiz, QuizAttempt
from app.utils.clock import now
from datetime import timedelta
from conftest import login


def test_admin_creates_course_and_assigns_instructor(client, world):
    login(client, "admin@t.test")
    r = client.post("/courses/new", data=dict(code="csai 301", title="Search", term="Fall 2026",
                                               instructor_id=world["inst2"].user_id))
    assert r.status_code == 302
    c = Course.query.filter_by(code="CSAI 301").first()
    assert c is not None and c.instructor_id == world["inst2"].user_id


def test_duplicate_course_same_term_rejected(client, world):
    login(client, "admin@t.test")
    r = client.post("/courses/new", data=dict(code="CSAI 203", title="x", term="Fall 2026",
                                               instructor_id=world["inst"].user_id))
    assert r.status_code == 400


def test_instructor_cannot_create_course(client, world):
    login(client, "inst@t.test")
    assert client.post("/courses/new", data={}).status_code == 403


def test_bulk_enroll_reports_unknown_ids_and_skips_them(client, world):
    login(client, "inst@t.test")
    cid = world["course"].course_id
    client.post(f"/courses/{cid}/enroll", data={"university_ids": "1001, 1002\n9999 1001"})
    assert Enrollment.query.filter_by(course_id=cid).count() == 2
    page = client.get(f"/courses/{cid}/enrollments")
    assert b"S1" in page.data and b"S2" in page.data
    r = client.post(f"/courses/{cid}/enroll", data={"university_ids": "7777"}, follow_redirects=True)
    assert b"Unknown IDs (skipped): 7777" in r.data


def test_only_course_owner_may_enroll(client, world):
    login(client, "inst2@t.test")
    cid = world["course"].course_id
    assert client.post(f"/courses/{cid}/enroll", data={"university_ids": "1001"}).status_code == 403
    assert Enrollment.query.count() == 0


def test_remove_student_keeps_attempts(client, world):
    cid = world["course"].course_id
    s1 = world["s1"]
    db.session.add(Enrollment(course_id=cid, student_id=s1.user_id))
    q = Quiz(course_id=cid, instructor_id=world["inst"].user_id, title="Q", duration_minutes=10,
             opens_at=now() - timedelta(days=1), closes_at=now() + timedelta(days=1), status="PUBLISHED")
    db.session.add(q); db.session.commit()
    db.session.add(QuizAttempt(quiz_id=q.quiz_id, student_id=s1.user_id, attempt_number=1,
                               deadline_at=now(), status="SUBMITTED"))
    db.session.commit()
    login(client, "inst@t.test")
    client.post(f"/courses/{cid}/unenroll/{s1.user_id}")
    assert Enrollment.query.count() == 0
    assert QuizAttempt.query.count() == 1


def test_unknown_course_404(client, world):
    login(client, "inst@t.test")
    assert client.get("/courses/999/enrollments").status_code == 404
