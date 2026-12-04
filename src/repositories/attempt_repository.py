"""
AttemptRepository — SQL data access for FR-11, FR-12, FR-13, and FR-15.

All SQL lives here (never inside Controllers). Key guarantees:
  - FR-11: Resuming an IN_PROGRESS attempt keeps the original `deadline_at`.
  - FR-12: Answers are upserted immediately on every selection change.
  - FR-13: Finalizing an attempt is atomic (prevents double-submit / NFR-01).
  - FR-15: Eligibility check + extra-attempt authorization consumption + attempt
           creation happen in ONE atomic DB transaction.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from src.core.db_singleton import DatabaseConnection, utc_now
from src.models.quiz_attempt_models import Answer, QuizAttempt, parse_dt


class AttemptEligibilityError(Exception):
    """Raised when a student already used their attempt without instructor approval."""


class AttemptRepository:
    def __init__(self, db: DatabaseConnection | None = None) -> None:
        self.db = db or DatabaseConnection()

    def get_quiz(self, quiz_id: int) -> dict[str, Any] | None:
        return self.db.fetchone("SELECT * FROM quizzes WHERE quiz_id = %s", (quiz_id,))

    def is_student_enrolled(self, course_id: int, student_id: int) -> bool:
        row = self.db.fetchone(
            "SELECT 1 AS ok FROM enrollments WHERE course_id = %s AND student_id = %s",
            (course_id, student_id),
        )
        return row is not None

    def get_quiz_questions(self, quiz_id: int) -> list[dict[str, Any]]:
        """Return ordered questions for a quiz (with options & answer key parsed from JSON)."""
        rows = self.db.fetchall(
            """
            SELECT qq.quiz_question_id, qq.position, qq.points_override,
                   q.question_id, q.text, q.type, q.options, q.correct_answer, q.points
            FROM quiz_questions qq
            JOIN questions q ON q.question_id = qq.question_id
            WHERE qq.quiz_id = %s
            ORDER BY qq.position ASC, qq.quiz_question_id ASC
            """,
            (quiz_id,),
        )
        for row in rows:
            if isinstance(row["options"], str):
                row["options"] = json.loads(row["options"])
            if isinstance(row["correct_answer"], str):
                row["correct_answer"] = json.loads(row["correct_answer"])
            row["effective_points"] = (
                float(row["points_override"])
                if row["points_override"] is not None
                else float(row["points"])
            )
        return rows

    def find_by_id(self, attempt_id: int, conn: Any = None) -> QuizAttempt | None:
        row = self.db.fetchone(
            "SELECT * FROM quiz_attempts WHERE attempt_id = %s", (attempt_id,), conn=conn
        )
        return QuizAttempt.from_row(row) if row else None

    def find_in_progress(
        self, student_id: int, quiz_id: int, conn: Any = None
    ) -> QuizAttempt | None:
        row = self.db.fetchone(
            """
            SELECT * FROM quiz_attempts
            WHERE student_id = %s AND quiz_id = %s AND status = 'IN_PROGRESS'
            LIMIT 1
            """,
            (student_id, quiz_id),
            conn=conn,
        )
        return QuizAttempt.from_row(row) if row else None

    def find_expired_in_progress(self, now: datetime | None = None) -> list[QuizAttempt]:
        current = now or utc_now()
        rows = self.db.fetchall(
            """
            SELECT * FROM quiz_attempts
            WHERE status = 'IN_PROGRESS' AND deadline_at <= %s
            ORDER BY deadline_at ASC
            """,
            (current,),
        )
        return [QuizAttempt.from_row(r) for r in rows]

    def has_valid_extended_authorization(
        self, student_id: int, quiz_id: int, now: datetime | None = None
    ) -> bool:
        """SRS A-8: Check if student holds an UNUSED authorization with expires_at >= now."""
        current = now or utc_now()
        rows = self.db.fetchall(
            """
            SELECT expires_at FROM attempt_authorizations
            WHERE quiz_id = %s AND student_id = %s AND status = 'UNUSED'
            """,
            (quiz_id, student_id),
        )
        for row in rows:
            exp = parse_dt(row.get("expires_at"))
            if exp is not None and current <= exp:
                return True
        return False

    def start_or_resume_atomic(
        self,
        student_id: int,
        quiz_id: int,
        duration_minutes: int,
        now: datetime | None = None,
    ) -> tuple[QuizAttempt, bool]:
        """
        FR-11 & FR-15:
        1. If an IN_PROGRESS attempt exists, resume it (keeping original deadline_at).
        2. Otherwise, if the student already took >= 1 attempt, require a valid UNUSED
           AttemptAuthorization and mark it USED inside the same transaction.
        3. Create the new attempt with `deadline_at = now + duration_minutes`.
        Returns (attempt, is_new).
        """
        current = now or utc_now()

        with self.db.transaction() as conn:
            # 1. Resume existing IN_PROGRESS attempt without resetting timer (FR-11)
            existing_active = self.find_in_progress(student_id, quiz_id, conn=conn)
            if existing_active is not None:
                return existing_active, False

            # 2. Count previous attempts (FR-15 — Business Rule A)
            prev_rows = self.db.fetchall(
                "SELECT attempt_id FROM quiz_attempts WHERE student_id = %s AND quiz_id = %s",
                (student_id, quiz_id),
                conn=conn,
            )
            attempt_count = len(prev_rows)
            consumed_auth_id: int | None = None

            if attempt_count >= 1:
                # Must have a valid UNUSED authorization from the instructor (Rule B)
                auth_rows = self.db.fetchall(
                    """
                    SELECT * FROM attempt_authorizations
                    WHERE quiz_id = %s AND student_id = %s AND status = 'UNUSED'
                    ORDER BY granted_at ASC
                    """,
                    (quiz_id, student_id),
                    conn=conn,
                )
                valid_auth = None
                for auth in auth_rows:
                    exp = parse_dt(auth.get("expires_at"))
                    if exp is None or current <= exp:
                        valid_auth = auth
                        break

                if valid_auth is None:
                    raise AttemptEligibilityError(
                        "Attempt already used; contact your instructor"
                    )

                self.db.execute(
                    """
                    UPDATE attempt_authorizations
                    SET status = 'USED', consumed_at = %s
                    WHERE authorization_id = %s AND status = 'UNUSED'
                    """,
                    (current, valid_auth["authorization_id"]),
                    conn=conn,
                )
                consumed_auth_id = int(valid_auth["authorization_id"])

            # 3. Insert the new attempt
            deadline_at = current + timedelta(minutes=duration_minutes)
            attempt_id = self.db.execute(
                """
                INSERT INTO quiz_attempts (
                    quiz_id, student_id, authorization_id, attempt_number,
                    started_at, deadline_at, submitted_at, status
                ) VALUES (%s, %s, %s, %s, %s, %s, NULL, 'IN_PROGRESS')
                """,
                (
                    quiz_id,
                    student_id,
                    consumed_auth_id,
                    attempt_count + 1,
                    current,
                    deadline_at,
                ),
                conn=conn,
            )
            # 4. Lock all questions used by this quiz (SDD Table 5: is_locked)
            self.db.execute(
                """
                UPDATE questions
                SET is_locked = 1
                WHERE question_id IN (
                    SELECT question_id FROM quiz_questions WHERE quiz_id = %s
                )
                """,
                (quiz_id,),
                conn=conn,
            )
            return self.find_by_id(attempt_id, conn=conn), True  # type: ignore[return-value]

    def save_answer(
        self,
        attempt_id: int,
        quiz_question_id: int,
        selected_options: list[str],
        saved_at: datetime | None = None,
    ) -> Answer:
        """FR-12: Upsert a student's selected option(s) immediately."""
        now = saved_at or utc_now()
        options_json = json.dumps(selected_options)
        existing = self.db.fetchone(
            "SELECT answer_id FROM answers WHERE attempt_id = %s AND quiz_question_id = %s",
            (attempt_id, quiz_question_id),
        )
        if existing:
            self.db.execute(
                "UPDATE answers SET selected_options = %s, saved_at = %s WHERE answer_id = %s",
                (options_json, now, existing["answer_id"]),
            )
            answer_id = int(existing["answer_id"])
        else:
            answer_id = self.db.execute(
                """
                INSERT INTO answers (attempt_id, quiz_question_id, selected_options, saved_at)
                VALUES (%s, %s, %s, %s)
                """,
                (attempt_id, quiz_question_id, options_json, now),
            )
        row = self.db.fetchone("SELECT * FROM answers WHERE answer_id = %s", (answer_id,))
        return Answer.from_row(row)  # type: ignore[arg-type]

    def get_answers_for_attempt(self, attempt_id: int) -> list[Answer]:
        rows = self.db.fetchall(
            "SELECT * FROM answers WHERE attempt_id = %s ORDER BY quiz_question_id ASC",
            (attempt_id,),
        )
        return [Answer.from_row(r) for r in rows]

    def finalize_attempt_atomic(
        self, attempt_id: int, final_status: str, submitted_at: datetime
    ) -> tuple[QuizAttempt | None, bool]:
        """
        FR-13 & NFR-01: Atomically mark IN_PROGRESS -> SUBMITTED or AUTO_SUBMITTED.
        Returns (attempt, transitioned). Duplicate calls get transitioned=False.
        """
        with self.db.transaction() as conn:
            attempt = self.find_by_id(attempt_id, conn=conn)
            if attempt is None or attempt.is_finalized:
                return attempt, False

            affected = self.db.execute(
                """
                UPDATE quiz_attempts
                SET status = %s, submitted_at = %s
                WHERE attempt_id = %s AND status = 'IN_PROGRESS'
                """,
                (final_status, submitted_at, attempt_id),
                conn=conn,
            )
            return self.find_by_id(attempt_id, conn=conn), affected > 0

    def log_audit(
        self,
        action: str,
        target_type: str,
        actor_id: int | None = None,
        target_id: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.db.execute(
            """
            INSERT INTO audit_records (actor_id, action, target_type, target_id, occurred_at, details)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                actor_id,
                action,
                target_type,
                target_id,
                utc_now(),
                json.dumps(details) if details else None,
            ),
        )
