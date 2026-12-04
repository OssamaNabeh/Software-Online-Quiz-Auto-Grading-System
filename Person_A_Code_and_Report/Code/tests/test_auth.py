"""FR-01 Login, Logout, Password Reset (+ NFR-02 idle timeout)."""
from datetime import timedelta
from app.extensions import db
from app.models import User
from app.utils.clock import now
from conftest import login


def test_login_success_redirects_to_role_home(client, world):
    r = login(client, "s1@t.test")
    assert r.status_code == 302 and r.location.endswith("/student/dashboard")
    client.post("/logout")
    assert login(client, "inst@t.test").location.endswith("/instructor/dashboard")
    client.post("/logout")
    assert login(client, "admin@t.test").location.endswith("/admin/dashboard")


def test_wrong_password_and_unknown_email_give_same_message(client, world):
    a = login(client, "s1@t.test", "bad")
    b = login(client, "nobody@t.test", "bad")
    assert a.status_code == b.status_code == 401
    assert b"Invalid email or password" in a.data and b"Invalid email or password" in b.data


def test_lock_after_five_failures_even_with_correct_password(client, world):
    for _ in range(5):
        login(client, "s1@t.test", "bad")
    assert login(client, "s1@t.test").status_code == 401  # locked
    u = User.query.filter_by(email="s1@t.test").first()
    assert u.is_locked()
    u.locked_until = now() - timedelta(minutes=1)  # lock expired
    db.session.commit()
    assert login(client, "s1@t.test").status_code == 302


def test_deactivated_account_cannot_login(client, world):
    world["s1"].account_status = "DEACTIVATED"
    db.session.commit()
    assert login(client, "s1@t.test").status_code == 401


def test_logout_ends_session(client, world):
    login(client, "s1@t.test")
    client.post("/logout")
    assert client.get("/student/dashboard").status_code == 302


def test_password_reset_single_use_and_expiry(client, app, world):
    client.post("/forgot-password", data={"email": "s1@t.test"})
    link = app.config["LAST_RESET_LINK"]
    path = link.split("localhost")[-1]
    r = client.post(path, data={"password": "NewPassword#1", "confirm_password": "NewPassword#1"})
    assert r.status_code == 302
    assert login(client, "s1@t.test", "NewPassword#1").status_code == 302
    client.post("/logout")
    assert client.get(path).status_code == 302  # token consumed -> redirected away


def test_expired_reset_token_rejected(client, world):
    u = world["s1"]
    token = u.issue_reset_token()
    u.reset_token_expires_at = now() - timedelta(minutes=1)
    db.session.commit()
    assert client.get(f"/reset-password/{token}").status_code == 302


def test_forgot_password_does_not_reveal_account(client, world):
    r1 = client.post("/forgot-password", data={"email": "s1@t.test"}, follow_redirects=True)
    r2 = client.post("/forgot-password", data={"email": "nobody@t.test"}, follow_redirects=True)
    assert b"If this email is registered" in r1.data and b"If this email is registered" in r2.data


def test_register_student_and_duplicate_rejected(client, app):
    data = dict(full_name="New S", email="new@t.test", university_id="9", password="Password#123", confirm_password="Password#123")
    assert client.post("/register", data=data).status_code == 302
    assert client.post("/register", data=data).status_code == 400
    u = User.query.filter_by(email="new@t.test").first()
    assert u.role == "STUDENT" and u.password_hash != "Password#123"


def test_idle_timeout_30_minutes(client, world):
    login(client, "s1@t.test")
    with client.session_transaction() as s:
        s["last_activity"] = now().timestamp() - 31 * 60
    r = client.get("/student/dashboard")
    assert r.status_code == 302 and r.location.endswith("/login")


def test_password_reset_ends_old_sessions(app, world):
    """UC-03 postcondition: old sessions ended."""
    old = app.test_client()
    login(old, "s1@t.test")
    assert old.get("/student/dashboard").status_code == 200
    world["s1"].consume_reset_token("BrandNew#12345")
    db.session.commit()
    r = old.get("/student/dashboard")
    assert r.status_code == 302 and "/login" in r.location


def test_login_page_and_faq_are_public(client):
    assert client.get("/login").status_code == 200
    assert b"Forgot password" in client.get("/login").data
    assert client.get("/faq").status_code == 200


def test_foreign_keys_enforced_on_sqlite(app):
    from sqlalchemy.exc import IntegrityError
    from app.models import Enrollment
    db.session.add(Enrollment(course_id=999, student_id=999))
    try:
        db.session.commit()
        assert False, "FK violation was not rejected"
    except IntegrityError:
        db.session.rollback()


def test_create_admin_cli(app):
    runner = app.test_cli_runner()
    r = runner.invoke(args=["create-admin", "--email", "Boss@T.test", "--name", "Boss", "--password", "LongPass#123"])
    assert r.exit_code == 0
    u = User.query.filter_by(email="boss@t.test").first()
    assert u.role == "ADMIN" and u.check_password("LongPass#123")
