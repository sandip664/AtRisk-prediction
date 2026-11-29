from datetime import datetime, timezone

from flask import abort, request
from flask_login import current_user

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
    if current_user.role != "admin" and section.teacher_id != current_user.teacher_id:
        abort(403)
    return section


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
