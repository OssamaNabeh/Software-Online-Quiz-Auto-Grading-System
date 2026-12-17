"""FR-10 Display of Available Quizzes (server-computed status)."""
from datetime import timedelta
from app.extensions import db
from app.models import Enrollment, Quiz, QuizAttempt, AttemptAuthorization
from app.models.availability import quiz_status_for
from app.utils.clock import now
from conftest import login


def mk_quiz(world, title="Q", o=-1, c=1, status="PUBLISHED", course=None):
    q = Quiz(course_id=(course or world["course"]).course_id, instructor_id=world["inst"].user_id,
             title=title, duration_minutes=30, opens_at=now() + timedelta(days=o),
             closes_at=now() + timedelta(days=c), status=status)
    db.session.add(q); db.session.commit()
    return q


def enroll(world, s="s1"):
    db.session.add(Enrollment(course_id=world["course"].course_id, student_id=world[s].user_id))
    db.session.commit()


def attempt(q, student, status, deadline_delta=0):
    a = QuizAttempt(quiz_id=q.quiz_id, student_id=student.user_id, attempt_number=1,
                    deadline_at=now() + timedelta(minutes=deadline_delta), status=status)
    db.session.add(a); db.session.commit()
    return a


def test_status_upcoming_available_closed(world):
    s = world["s1"].user_id
    assert quiz_status_for(mk_quiz(world, o=1, c=2), s, now()).label == "Upcoming"
    st = quiz_status_for(mk_quiz(world, o=-1, c=1), s, now())
    assert st.label == "Available" and st.can_start
    assert quiz_status_for(mk_quiz(world, o=-3, c=-1), s, now()).label == "Closed"


def test_status_in_progress_attempt_used_completed(world):
    s = world["s1"]
    q1 = mk_quiz(world, "a"); attempt(q1, s, "IN_PROGRESS", 10)
    st = quiz_status_for(q1, s.user_id, now())
    assert st.label == "In progress" and st.can_resume and not st.can_start
    q2 = mk_quiz(world, "b"); attempt(q2, s, "SUBMITTED")
    st = quiz_status_for(q2, s.user_id, now())
    assert st.label == "Attempt used" and not st.can_start        # Rule A
    q3 = mk_quiz(world, "c", o=-3, c=-1); attempt(q3, s, "SUBMITTED")
    assert quiz_status_for(q3, s.user_id, now()).label == "Completed"


def test_unused_authorization_makes_quiz_startable_again(world):
    s = world["s1"]
    q = mk_quiz(world); attempt(q, s, "SUBMITTED")
    db.session.add(AttemptAuthorization(quiz_id=q.quiz_id, student_id=s.user_id,
                                        instructor_id=world["inst"].user_id, reason="tech issue"))
    db.session.commit()
    assert quiz_status_for(q, s.user_id, now()).can_start          # Rule B
    AttemptAuthorization.query.first().status = "REVOKED"; db.session.commit()
    assert not quiz_status_for(q, s.user_id, now()).can_start


def test_dashboard_shows_only_my_enrolled_published_quizzes(client, world):
    enroll(world, "s1")
    mk_quiz(world, "Visible Quiz")
    mk_quiz(world, "Draft Quiz", status="DRAFT")
    from app.models import Course
    other = Course(code="OTH 101", title="Other", term="Fall 2026", instructor_id=world["inst"].user_id)
    db.session.add(other); db.session.commit()
    mk_quiz(world, "Other Course Quiz", course=other)
    login(client, "s1@t.test")
    html = client.get("/student/dashboard").data.decode()
    assert "Visible Quiz" in html and "Draft Quiz" not in html and "Other Course Quiz" not in html
    login_s2 = client.post("/logout") and login(client, "s2@t.test")
    assert "Visible Quiz" not in client.get("/student/dashboard").data.decode()  # not enrolled


def test_dashboard_status_filter_and_start_button(client, world):
    enroll(world)
    mk_quiz(world, "Open Now"); mk_quiz(world, "Later", o=2, c=3)
    login(client, "s1@t.test")
    html = client.get("/student/dashboard?status=Upcoming").data.decode()
    assert "Later" in html and "Open Now" not in html and "Not open yet" in html
    assert "Start" in client.get("/student/dashboard?status=Available").data.decode()
