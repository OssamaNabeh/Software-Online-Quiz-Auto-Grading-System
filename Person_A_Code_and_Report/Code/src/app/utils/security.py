"""Controller-layer security helpers: RBAC (FR-02), ownership, CSRF, audit."""
import secrets
from functools import wraps

from flask import abort, redirect, request, session, url_for, flash

from ..extensions import db
from ..models.audit import AuditRecord
from ..models.user import User


def current_user():
    """Return the logged-in, ACTIVE User (or None). Cached per request."""
    # cached on the request environ (not on g): g is shared when an app context is already pushed
    if "quiz.current_user" in request.environ:
        return request.environ["quiz.current_user"]
    uid = session.get("user_id")
    user = db.session.get(User, uid) if uid else None
    if user is not None and user.account_status != "ACTIVE":
        user = None
    if user is not None and session.get("fp") != user.session_fingerprint():
        user = None  # password changed after this session started -> session is void
    request.environ["quiz.current_user"] = user
    return user


def log_audit(action, target_type, target_id=None, details=None, actor_id="auto", commit=True):
    """Controller initiates the audit entry; the AuditRecord model persists it (append-only)."""
    if actor_id == "auto":
        u = current_user()
        actor_id = u.user_id if u else None
    AuditRecord.record(actor_id, action, target_type, target_id, details)
    if commit:
        db.session.commit()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    """FR-02: server-side role check. Denied requests -> 403 + audit entry."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user().role not in roles:
                deny("ROLE")
            return view(*args, **kwargs)
        return wrapped
    return decorator


def deny(kind):
    log_audit("ACCESS_DENIED", "ROUTE", None, {"reason": kind, "path": request.path})
    abort(403)


def ensure_owner(owner_id):
    """Ownership check (FR-02): only the owning user may continue."""
    user = current_user()
    if user is None or user.user_id != owner_id:
        deny("OWNERSHIP")


def home_endpoint_for(user):
    return {
        "STUDENT": "dashboard.student_dashboard",
        "INSTRUCTOR": "dashboard.instructor_dashboard",
        "ADMIN": "dashboard.admin_dashboard",
    }[user.role]


def csrf_token():
    token = session.get("_csrf")
    if not token:
        token = secrets.token_urlsafe(24)
        session["_csrf"] = token
    return token
