"""FR-20 (UC-24) + Rule D: a student sees only their own results, only while a release covers them."""
from datetime import timedelta
from app.extensions import db
from app.models import (Answer, AuditRecord, Enrollment, Grade, Question, QuestionBank, Quiz,
                        QuizAttempt, QuizQuestion, ResultVisibilitySetting)
from app.models.results import released_results
from app.utils.clock import now
from conftest import login

T0 = None


def mk_quiz(world, policy="FIRST"):
    q = Quiz(course_id=world["course"].course_id, instructor_id=world["inst"].user_id, title="Midterm",
             duration_minutes=30, opens_at=now() - timedelta(days=2), closes_at=now() + timedelta(days=2),
             status="PUBLISHED", grade_policy=policy)
    db.session.add(q)
    for s in ("s1", "s2"):
        db.session.add(Enrollment(course_id=world["course"].course_id, student_id=world[s].user_id))
    db.session.commit()
    return q


def mk_graded(quiz, student, number, pct, finalized):
    a = QuizAttempt(quiz_id=quiz.quiz_id, student_id=student.user_id, attempt_number=number,
                    deadline_at=finalized, submitted_at=finalized, status="SUBMITTED")
    db.session.add(a); db.session.flush()
    db.session.add(Grade(attempt_id=a.attempt_id, total_score=pct * 30 / 100, max_score=30,
                         percentage=pct, finalized_at=finalized))
    db.session.commit()
    return a


def release(quiz, world, through, student=None, state="RELEASED", feedback=False):
    db.session.add(ResultVisibilitySetting(quiz_id=quiz.quiz_id, instructor_id=world["inst"].user_id,
                                           student_id=student.user_id if student else None, state=state,
                                           released_at=now(), covers_grades_finalized_through=through,
                                           show_answer_feedback=feedback))
    db.session.commit()


def page(client, quiz):
    return client.get(f"/student/quizzes/{quiz.quiz_id}/results")


def test_not_released_by_default(client, world):
    q = mk_quiz(world); mk_graded(q, world["s1"], 1, 85, now() - timedelta(hours=1))
    login(client, "s1@t.test")
    r = page(client, q)
    assert r.status_code == 200 and b"Results not released yet" in r.data and b"85.0" not in r.data


def test_released_shows_score_policy_and_official_grade(client, world):
    q = mk_quiz(world); t = now() - timedelta(hours=1)
    mk_graded(q, world["s1"], 1, 85, t); release(q, world, now())
    login(client, "s1@t.test")
    html = page(client, q).data.decode()
    assert "85.0%" in html and "Policy: FIRST" in html and "25.5 / 30.0" in html


def test_extra_attempt_graded_after_release_stays_hidden(world):
    q = mk_quiz(world, "LATEST"); t1 = now() - timedelta(hours=3)
    mk_graded(q, world["s1"], 1, 60, t1)
    release(q, world, t1 + timedelta(minutes=5))
    mk_graded(q, world["s1"], 2, 95, now())                 # finalized after the release
    res = released_results(q, world["s1"].user_id)
    assert [r.attempt.attempt_number for r in res.rows] == [1]
    assert res.official.attempt.attempt_number == 1          # hidden 95% never leaks into official grade
    release(q, world, now() + timedelta(minutes=1))          # released again -> now covered
    res = released_results(q, world["s1"].user_id)
    assert [r.attempt.attempt_number for r in res.rows] == [1, 2]
    assert res.official.attempt.attempt_number == 2          # LATEST


def test_policies_first_latest_best(world):
    for policy, expected in (("FIRST", 1), ("LATEST", 3), ("BEST", 2)):
        q = mk_quiz(world, policy) if policy == "FIRST" else Quiz(
            course_id=world["course"].course_id, instructor_id=world["inst"].user_id, title=policy,
            duration_minutes=30, opens_at=now(), closes_at=now() + timedelta(days=1), status="PUBLISHED",
            grade_policy=policy)
        if policy != "FIRST":
            db.session.add(q); db.session.commit()
        base = now() - timedelta(hours=5)
        for n, pct in ((1, 50), (2, 90), (3, 70)):
            mk_graded(q, world["s1"], n, pct, base + timedelta(minutes=n))
        release(q, world, now())
        assert released_results(q, world["s1"].user_id).official.attempt.attempt_number == expected


def test_hide_after_release_hides_again(client, world):
    q = mk_quiz(world); mk_graded(q, world["s1"], 1, 85, now() - timedelta(hours=1))
    release(q, world, now())
    release(q, world, now(), state="HIDDEN")
    login(client, "s1@t.test")
    assert b"Results not released yet" in page(client, q).data


def test_release_for_one_student_only(client, world):
    q = mk_quiz(world); t = now() - timedelta(hours=1)
    mk_graded(q, world["s1"], 1, 85, t); mk_graded(q, world["s2"], 1, 40, t)
    release(q, world, now(), student=world["s1"])
    login(client, "s1@t.test")
    assert b"85.0%" in page(client, q).data
    client.post("/logout"); login(client, "s2@t.test")
    html = page(client, q).data.decode()
    assert "Results not released yet" in html and "40.0" not in html


def test_student_never_sees_another_students_results(client, world):
    q = mk_quiz(world); t = now() - timedelta(hours=1)
    mk_graded(q, world["s1"], 1, 85, t); mk_graded(q, world["s2"], 1, 40, t)
    release(q, world, now())
    login(client, "s2@t.test")
    html = page(client, q).data.decode()
    assert "40.0%" in html and "85.0" not in html


def test_attempt_detail_foreign_is_403_with_audit_and_unreleased_own_is_404(client, world):
    q = mk_quiz(world); t = now() - timedelta(hours=1)
    a1 = mk_graded(q, world["s1"], 1, 85, t)
    release(q, world, now(), student=world["s1"], feedback=True)
    login(client, "s2@t.test")
    assert client.get(f"/student/results/attempts/{a1.attempt_id}").status_code == 403
    assert AuditRecord.query.filter_by(action="ACCESS_DENIED").count() == 1
    client.post("/logout"); login(client, "s1@t.test")
    a_hidden = mk_graded(q, world["s1"], 2, 99, now() + timedelta(minutes=5))    # not covered
    assert client.get(f"/student/results/attempts/{a_hidden.attempt_id}").status_code == 404
    assert client.get("/student/results/attempts/99999").status_code == 404


def test_feedback_only_when_enabled(client, world):
    q = mk_quiz(world); t = now() - timedelta(hours=1)
    a = mk_graded(q, world["s1"], 1, 50, t)
    bank = QuestionBank(name="B", instructor_id=world["inst"].user_id); db.session.add(bank); db.session.flush()
    qs = []
    for i, txt in enumerate(["What is ACID?", "Pick SQL aggregates"], start=1):
        question = Question(bank_id=bank.bank_id, text=txt, type="SINGLE_CHOICE", options=["a", "b"],
                            correct_answer=["a"], points=2)
        db.session.add(question); db.session.flush()
        qq = QuizQuestion(quiz_id=q.quiz_id, question_id=question.question_id, position=i)
        db.session.add(qq); db.session.flush(); qs.append(qq)
    db.session.add(Answer(attempt_id=a.attempt_id, quiz_question_id=qs[0].quiz_question_id,
                          selected_options=["a"], is_correct=True, awarded_points=2))
    db.session.commit()                                      # second question left unanswered
    release(q, world, now(), feedback=False)
    login(client, "s1@t.test")
    html = client.get(f"/student/results/attempts/{a.attempt_id}").data.decode()
    assert "Answer feedback is not enabled" in html and "What is ACID?" not in html
    release(q, world, now(), feedback=True)
    html = client.get(f"/student/results/attempts/{a.attempt_id}").data.decode()
    assert "What is ACID?" in html and "Correct" in html and "Not answered" in html
    assert "2.0 / 2.0" in html


def test_only_students_and_only_known_quizzes(client, world):
    q = mk_quiz(world)
    login(client, "inst@t.test")
    assert page(client, q).status_code == 403
    client.post("/logout"); login(client, "s1@t.test")
    assert client.get("/student/quizzes/9999/results").status_code == 404


def test_student_not_enrolled_and_without_attempts_gets_404(client, world):
    q = Quiz(course_id=world["course"].course_id, instructor_id=world["inst"].user_id, title="Q",
             duration_minutes=10, opens_at=now(), closes_at=now() + timedelta(days=1), status="PUBLISHED")
    db.session.add(q); db.session.commit()
    login(client, "s1@t.test")                                # s1 is not enrolled here
    assert page(client, q).status_code == 404


def test_dashboard_links_to_results_after_an_attempt(client, world):
    q = mk_quiz(world); mk_graded(q, world["s1"], 1, 85, now() - timedelta(hours=1))
    login(client, "s1@t.test")
    html = client.get("/student/dashboard").data.decode()
    assert f"/student/quizzes/{q.quiz_id}/results" in html
