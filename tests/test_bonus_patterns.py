"""Unit tests for Bonus 1A (Blueprints), 1B (App Factory), and 1D (Singleton, Adapter, Strategy)."""
from datetime import datetime
from decimal import Decimal
import json
import pytest

from app import create_app
from app.adapters import (
    CsvGradeExportAdapter,
    JsonGradeExportAdapter,
    get_export_adapter,
)
from app.config import DevelopmentConfig, ProductionConfig, TestingConfig, resolve_config
from app.strategies.grading_strategy import (
    MultipleSelectStrategy,
    SingleChoiceStrategy,
    TrueFalseStrategy,
    get_grading_strategy,
)
from app.utils.clock import ServerClock, now


# ---------------- Bonus 1A: Modular Flask Blueprints ----------------

def test_all_domain_blueprints_registered():
    app = create_app("testing")
    expected = {
        "auth",
        "dashboard",
        "courses",
        "profile",
        "admin",
        "student_results",
        "question_banks",
        "questions",
        "quizzes",
        "instructor_review",
        "attempts",
    }
    assert expected.issubset(set(app.blueprints.keys()))


# ---------------- Bonus 1B: Application Factory (create_app(config_name)) ----------------

def test_create_app_supports_named_environments():
    dev_app = create_app("development")
    test_app = create_app("testing")
    prod_app = create_app("production")

    assert dev_app.config["ENV_NAME"] == "development"
    assert dev_app.config["DEBUG"] is True

    assert test_app.config["ENV_NAME"] == "testing"
    assert test_app.config["TESTING"] is True
    assert test_app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"

    assert prod_app.config["ENV_NAME"] == "production"
    assert prod_app.config["DEBUG"] is False
    assert prod_app.config["TESTING"] is False


def test_create_app_rejects_unknown_config_name():
    with pytest.raises(ValueError, match="Unknown configuration name"):
        create_app("staging_invalid")


def test_create_app_instances_are_isolated():
    app1 = create_app("testing")
    app2 = create_app("testing")
    assert app1 is not app2
    assert resolve_config("development") is DevelopmentConfig
    assert resolve_config("testing") is TestingConfig
    assert resolve_config("production") is ProductionConfig


# ---------------- Bonus 1D: Singleton Pattern (ServerClock) ----------------

def test_server_clock_is_singleton_and_supports_freeze():
    c1 = ServerClock()
    c2 = ServerClock()
    assert c1 is c2

    fixed = datetime(2026, 12, 19, 12, 30, 0)
    try:
        c1.freeze(fixed)
        assert c2.now() == fixed
        assert now() == fixed
    finally:
        c1.reset()

    live = now()
    assert isinstance(live, datetime)
    assert live.tzinfo is None


# ---------------- Bonus 1D: Adapter Pattern (GradeExportAdapter) ----------------

def test_csv_and_json_grade_export_adapters():
    headers = ["Student ID", "Student Name", "Score"]
    rows = [[1, "Osama Nabih", 95.0], [2, "Rawda Kamal", 88.5]]

    csv_adapter = get_export_adapter("csv")
    assert isinstance(csv_adapter, CsvGradeExportAdapter)
    csv_payload = csv_adapter.export(headers, rows, "quiz_1_grades")
    assert csv_payload.mimetype == "text/csv"
    assert csv_payload.filename == "quiz_1_grades.csv"
    assert "Osama Nabih" in csv_payload.content
    assert "95.0" in csv_payload.content

    json_adapter = get_export_adapter("json")
    assert isinstance(json_adapter, JsonGradeExportAdapter)
    json_payload = json_adapter.export(headers, rows, "quiz_1_grades")
    assert json_payload.mimetype == "application/json"
    assert json_payload.filename == "quiz_1_grades.json"
    parsed = json.loads(json_payload.content)
    assert len(parsed) == 2
    assert parsed[0]["Student Name"] == "Osama Nabih"

    with pytest.raises(ValueError, match="Unsupported export format"):
        get_export_adapter("xml")


# ---------------- Bonus 1D: Strategy Pattern (GradingStrategy) ----------------

def test_grading_strategies_all_question_types():
    sc = get_grading_strategy("SINGLE_CHOICE")
    assert isinstance(sc, SingleChoiceStrategy)
    assert sc.grade(["A"], ["A"], Decimal("5")) == (True, Decimal("5"))
    assert sc.grade(["B"], ["A"], Decimal("5")) == (False, Decimal("0.00"))

    ms = get_grading_strategy("MULTIPLE_SELECT")
    assert isinstance(ms, MultipleSelectStrategy)
    assert ms.grade(["B", "A"], ["A", "B"], Decimal("4")) == (True, Decimal("4"))
    assert ms.grade(["A"], ["A", "B"], Decimal("4")) == (False, Decimal("0.00"))

    tf = get_grading_strategy("TRUE_FALSE")
    assert isinstance(tf, TrueFalseStrategy)
    assert tf.grade(["true"], ["True"], Decimal("2")) == (True, Decimal("2"))
    assert tf.grade(["False"], ["True"], Decimal("2")) == (False, Decimal("0.00"))

    with pytest.raises(ValueError, match="Unsupported question type"):
        get_grading_strategy("ESSAY")
