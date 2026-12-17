import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pytest
from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import Administrator, Instructor, Student, Course, Enrollment


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(cls, email, name="User", uid=None, pw="Password#123"):
    u = cls(full_name=name, email=email, university_id=uid, password_hash="x")
    u.set_password(pw)
    db.session.add(u)
    db.session.commit()
    return u


@pytest.fixture
def world(app):
    admin = make_user(Administrator, "admin@t.test", "Admin")
    inst = make_user(Instructor, "inst@t.test", "Inst")
    inst2 = make_user(Instructor, "inst2@t.test", "Inst2")
    s1 = make_user(Student, "s1@t.test", "S1", "1001")
    s2 = make_user(Student, "s2@t.test", "S2", "1002")
    course = Course(code="CSAI 203", title="SE", term="Fall 2026", instructor_id=inst.user_id)
    db.session.add(course)
    db.session.commit()
    return dict(admin=admin, inst=inst, inst2=inst2, s1=s1, s2=s2, course=course)


def login(client, email, pw="Password#123"):
    return client.post("/login", data={"email": email, "password": pw}, follow_redirects=False)
