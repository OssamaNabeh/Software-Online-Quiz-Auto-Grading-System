"""FR-03 (UC-04): users change their own name and password; role and ID are not editable."""
from app.extensions import db
from app.models import AuditRecord, User
from conftest import login


def test_profile_requires_login(client, world):
    r = client.get("/profile")
    assert r.status_code == 302 and "/login" in r.location


def test_every_role_can_open_own_profile(client, world):
    for email in ("s1@t.test", "inst@t.test", "admin@t.test"):
        login(client, email)
        r = client.get("/profile")
        assert r.status_code == 200 and email.encode() in r.data
        client.post("/logout")


def test_update_name(client, world):
    login(client, "s1@t.test")
    r = client.post("/profile/name", data={"full_name": "  New   Name  "})
    assert r.status_code == 302
    assert db.session.get(User, world["s1"].user_id).full_name == "New Name"
    assert AuditRecord.query.filter_by(action="PROFILE_UPDATED").count() == 1


def test_invalid_names_rejected(client, world):
    login(client, "s1@t.test")
    assert client.post("/profile/name", data={"full_name": "   "}).status_code == 400
    assert client.post("/profile/name", data={"full_name": "x" * 101}).status_code == 400
    assert db.session.get(User, world["s1"].user_id).full_name == "S1"


def test_role_email_and_university_id_cannot_be_changed_by_user(client, world):
    login(client, "s1@t.test")
    client.post("/profile/name", data={"full_name": "S1 Renamed", "role": "ADMIN",
                                       "email": "hacker@t.test", "university_id": "666"})
    u = db.session.get(User, world["s1"].user_id)
    assert (u.role, u.email, u.university_id) == ("STUDENT", "s1@t.test", "1001")
    assert client.get("/admin/dashboard").status_code == 403


def test_change_password_success(client, world):
    login(client, "s1@t.test")
    r = client.post("/profile/password", data={"current_password": "Password#123",
                                               "new_password": "Another#Pass1", "confirm_password": "Another#Pass1"})
    assert r.status_code == 302
    assert client.get("/student/dashboard").status_code == 200       # this session stays valid
    client.post("/logout")
    assert login(client, "s1@t.test", "Password#123").status_code == 401
    assert login(client, "s1@t.test", "Another#Pass1").status_code == 302
    assert AuditRecord.query.filter_by(action="PASSWORD_CHANGED").count() == 1


def test_wrong_current_weak_mismatch_and_same_password_rejected(client, world):
    login(client, "s1@t.test")
    bad = [
        {"current_password": "wrong", "new_password": "Another#Pass1", "confirm_password": "Another#Pass1"},
        {"current_password": "Password#123", "new_password": "short", "confirm_password": "short"},
        {"current_password": "Password#123", "new_password": "Another#Pass1", "confirm_password": "Different#1"},
        {"current_password": "Password#123", "new_password": "Password#123", "confirm_password": "Password#123"},
    ]
    for data in bad:
        assert client.post("/profile/password", data=data).status_code == 400
    assert db.session.get(User, world["s1"].user_id).check_password("Password#123")


def test_password_change_voids_other_sessions(app, world):
    first, second = app.test_client(), app.test_client()
    login(first, "s1@t.test")
    login(second, "s1@t.test")
    first.post("/profile/password", data={"current_password": "Password#123",
                                          "new_password": "Another#Pass1", "confirm_password": "Another#Pass1"})
    assert first.get("/student/dashboard").status_code == 200
    r = second.get("/student/dashboard")
    assert r.status_code == 302 and "/login" in r.location
