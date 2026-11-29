from flask import Blueprint, render_template

from app.extensions import db


errors_bp = Blueprint("errors", __name__)


def _render_error(status_code, error):
    if status_code == 500:
        db.session.rollback()
    message = getattr(error, "description", "")
    return render_template(f"errors/{status_code}.html", message=message), status_code


@errors_bp.app_errorhandler(400)
def bad_request(error):
    return _render_error(400, error)


@errors_bp.app_errorhandler(401)
def unauthorized(error):
    return _render_error(401, error)


@errors_bp.app_errorhandler(403)
def forbidden(error):
    return _render_error(403, error)


@errors_bp.app_errorhandler(404)
def not_found(error):
    return _render_error(404, error)


@errors_bp.app_errorhandler(429)
def too_many_requests(error):
    return _render_error(429, error)


@errors_bp.app_errorhandler(500)
def internal_error(error):
    return _render_error(500, error)
