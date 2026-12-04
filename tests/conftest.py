"""Pytest fixtures for Part C (FR-11 to FR-15: Quiz Taking & Auto-Grading)."""

from __future__ import annotations

from typing import Any, Generator

import pytest
from flask import Flask
from flask.testing import FlaskClient

from src.app import create_app
from src.core.db_singleton import DatabaseConnection
from src.database.seed import seed_sample_quiz


@pytest.fixture()
def app() -> Generator[Flask, None, None]:
    """Fresh Flask app with an isolated in-memory SQLite database per test."""
    flask_app = create_app(testing=True)
    yield flask_app
    DatabaseConnection.reset_instance()


@pytest.fixture()
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture()
def seeded(app: Flask) -> dict[str, Any]:
    """Seed 1 student, 1 course, and 1 published quiz with 3 questions (SC, MS, TF)."""
    db = DatabaseConnection()
    info = seed_sample_quiz(db=db)
    qq_rows = db.fetchall(
        "SELECT quiz_question_id FROM quiz_questions WHERE quiz_id = %s ORDER BY position ASC",
        (info["quiz_id"],),
    )
    return {
        "quiz_id": info["quiz_id"],
        "student_id": info["student_id"],
        "qq_ids": [int(r["quiz_question_id"]) for r in qq_rows],
    }


def set_student_session(client: FlaskClient, student_id: int) -> None:
    """Authenticate test client as a student."""
    with client.session_transaction() as sess:
        sess["user_id"] = student_id
        sess["role"] = "STUDENT"
        sess["full_name"] = "Osama Nabih"
