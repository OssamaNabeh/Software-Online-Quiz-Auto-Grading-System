"""FR-02 Role-Based Access Control."""
from app.models import AuditRecord
from conftest import login


def test_anonymous_redirected_to_login(client, world):
    for url in ["/student/dashboard", "/instructor/dashboard", "/admin/dashboard", "/courses/"]:
        r = client.get(url)
        assert r.status_code == 302 and "/login" in r.location


def test_student_denied_instructor_and_admin_pages_with_audit(client, world):
    login(client, "s1@t.test")
    assert client.get("/instructor/dashboard").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/courses/new").status_code == 403
    assert AuditRecord.query.filter_by(action="ACCESS_DENIED").count() == 3


def test_instructor_cannot_open_admin_or_student_pages(client, world):
    login(client, "inst@t.test")
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/student/dashboard").status_code == 403


def test_admin_cannot_use_student_dashboard(client, world):
    login(client, "admin@t.test")
    assert client.get("/admin/dashboard").status_code == 200
    assert client.get("/student/dashboard").status_code == 403


def test_forbidden_page_has_no_stack_trace(client, world):
    login(client, "s1@t.test")
    r = client.get("/admin/dashboard")
    assert b"Traceback" not in r.data and b"Access denied" in r.data


def test_admin_audit_page_only_for_admin_and_shows_denials(client, world):
    login(client, "s1@t.test")
    assert client.get("/admin/audit").status_code == 403
    client.post("/logout")
    login(client, "admin@t.test")
    r = client.get("/admin/audit?action=ACCESS_DENIED")
    assert r.status_code == 200 and b"ACCESS_DENIED" in r.data
