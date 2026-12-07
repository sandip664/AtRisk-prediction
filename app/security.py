from datetime import datetime, timezone
from functools import wraps

from flask import abort, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models import AuditLog, Section


def sanitize_text(value, max_length=500):
    if value is None:
        return ""
    return str(value).replace("\x00", "").strip()[:max_length]


def sanitize_csv_value(value):
    if value is None:
        return ""
    text = str(value).strip()
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


def get_current_user():
    return current_user


def verify_section_access(section_id):
    section = db.session.get(Section, section_id)
    if section is None:
        abort(404)
    if not current_user.is_authenticated:
        abort(401)
    if not current_user.active or current_user.role not in {"teacher", "admin"}:
        abort(403)
    if not section.active:
        abort(404)
    if current_user.role == "teacher" and section.teacher_id != current_user.id:
        abort(403)
    return section


def teacher_or_admin_required(view):
    @login_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.active or current_user.role not in {"teacher", "admin"}:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @login_required
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.active or current_user.role != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def log_audit(user_id, action, resource, details=""):
    entry = AuditLog(
        user_id=user_id,
        action=sanitize_text(action, 50),
        resource=sanitize_text(resource, 100),
        ip_address=sanitize_text(request.remote_addr, 45),
        details=sanitize_text(details, 255),
        timestamp=datetime.now(timezone.utc),
    )
    db.session.add(entry)
    db.session.commit()
