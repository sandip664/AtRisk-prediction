from flask import Blueprint, render_template


data_entry_bp = Blueprint("data_entry", __name__)


def placeholder(title, message):
    return render_template(
        "placeholder.html",
        page_title=title,
        page_message=message,
    )


@data_entry_bp.route("/record-attendance")
def record_attendance():
    return placeholder(
        "Record Attendance",
        "Attendance entry will be available here when the data-entry workflow is implemented.",
    )


@data_entry_bp.route("/assessments")
def assessments_list():
    return placeholder(
        "Assessments",
        "Assessment setup and marks entry will be available here soon.",
    )


@data_entry_bp.route("/assignments")
def assignments_list():
    return placeholder(
        "Assignments",
        "Coursework and assignment tracking will be available here soon.",
    )


@data_entry_bp.route("/indicators")
def view_indicators():
    return placeholder(
        "Extended Indicators",
        "LMS engagement, academic preparedness, and peer collaboration management will be available here soon.",
    )
