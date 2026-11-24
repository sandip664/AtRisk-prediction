from flask import Blueprint, render_template


errors_bp = Blueprint("errors", __name__)


@errors_bp.app_errorhandler(404)
def not_found(error):
    return render_template(
        "placeholder.html",
        page_title="Page Not Found",
        page_message="The requested page could not be found.",
    ), 404


@errors_bp.app_errorhandler(500)
def internal_error(error):
    return render_template(
        "placeholder.html",
        page_title="Internal Server Error",
        page_message="An unexpected error occurred.",
    ), 500
