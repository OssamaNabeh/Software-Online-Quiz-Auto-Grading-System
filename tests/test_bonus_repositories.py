"""Unit tests for Bonus 1C — Repository Pattern Layer."""
from datetime import timedelta

from app.models.quiz import Question, QuestionBank, Quiz
from app.repositories import (
    AnswerRepository,
    AttemptRepository,
    AuditRepository,
    CourseRepository,
    GradeRepository,
    QuestionBankRepository,
    QuestionRepository,
    QuizRepository,
    UserRepository,
)
from app.utils.clock import now


def test_user_and_audit_repositories(world):
    user_repo = UserRepository()
    audit_repo = AuditRepository()

    assert user_repo.get_by_email("inst@t.test").user_id == world["inst"].user_id
    assert user_repo.get_by_id(world["s1"].user_id).email == "s1@t.test"
    assert len(user_repo.get_all()) >= 5
    assert user_repo.count_all() >= 5
    assert user_repo.count_by_role("STUDENT") == 2
    assert len(user_repo.list_active_instructors()) == 2
    assert isinstance(audit_repo.list_recent(limit=5), list)
    assert isinstance(audit_repo.list_by_action(action=None, limit=10), list)


def test_course_and_quiz_repositories(world):
    course_repo = CourseRepository()
    quiz_repo = QuizRepository()
    bank_repo = QuestionBankRepository()
    question_repo = QuestionRepository()

    course = world["course"]
    inst = world["inst"]
    s1 = world["s1"]

    assert course_repo.get_by_code_and_term("CSAI 203", "Fall 2026").course_id == course.course_id
    assert len(course_repo.list_by_instructor(inst.user_id)) == 1
    assert len(course_repo.list_all_ordered()) == 1
    assert course_repo.count_all() == 1
    assert course_repo.count_enrollments(course.course_id) == 0
    assert course_repo.get_enrolled_course_ids(s1.user_id) == []

    # Empty course list returns empty quizzes list cleanly
    assert quiz_repo.list_published_for_courses([]) == []

    bank = QuestionBank(name="SE Bank", topic="Patterns", instructor_id=inst.user_id)
    bank_repo.add(bank)
    bank_repo.commit()
    assert bank_repo.get_active_owned(bank.bank_id, inst.user_id) is not None
    assert len(bank_repo.list_active_by_instructor(inst.user_id)) == 1

    q = Question(
        bank_id=bank.bank_id,
        type="TRUE_FALSE",
        text="Repository decouples controllers from ORM?",
        options=["True", "False"],
        correct_answer=["True"],
        points=2,
        topic="Patterns",
        difficulty="EASY",
        status="ACTIVE",
    )
    question_repo.add(q)
    question_repo.commit()
    assert len(question_repo.list_active_in_bank(bank.bank_id, topic="Patterns", difficulty="EASY")) == 1

    t = now()
    quiz = Quiz(
        course_id=course.course_id,
        instructor_id=inst.user_id,
        title="Patterns Quiz",
        duration_minutes=20,
        opens_at=t - timedelta(hours=1),
        closes_at=t + timedelta(hours=1),
        status="PUBLISHED",
    )
    quiz_repo.add(quiz)
    quiz_repo.commit()
    assert quiz_repo.get_owned_quiz(quiz.quiz_id, inst.user_id) is not None
    assert len(quiz_repo.list_by_instructor(inst.user_id)) == 1
    assert len(quiz_repo.list_published_for_courses([course.course_id])) == 1
    assert quiz_repo.list_quiz_questions_with_details(quiz.quiz_id) == []
    assert quiz_repo.get_quiz_question(999999) is None

    # BaseRepository delete + rollback sanity
    temp_bank = QuestionBank(name="Temp", topic="Temp", instructor_id=inst.user_id)
    bank_repo.add(temp_bank)
    bank_repo.flush()
    bank_repo.delete(temp_bank)
    bank_repo.commit()
    assert bank_repo.get_by_id(temp_bank.bank_id) is None

    # Attempt / Answer / Grade repositories empty checks
    attempt_repo = AttemptRepository()
    answer_repo = AnswerRepository()
    grade_repo = GradeRepository()
    assert attempt_repo.list_by_quiz(quiz.quiz_id) == []
    assert attempt_repo.has_student_attempt(quiz.quiz_id, s1.user_id) is False
    assert attempt_repo.list_expired_in_progress(t) == []
    assert answer_repo.list_by_attempt(999999) == []
    assert grade_repo.get_by_attempt(999999) is None
