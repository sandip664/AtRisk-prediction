from collections import Counter

from flask import Blueprint, abort, render_template, request
from flask_login import current_user, login_required

from app.models import Section, Student
from app.security import teacher_or_admin_required


dashboard_bp = Blueprint("dashboard", __name__)

THRESHOLD_REASON_FACTORS = {
    "ATTENDANCE",
    "MARKS",
    "FORMATIVE",
    "ASSIGNMENT",
    "LMS",
    "PREPAREDNESS",
    "COLLABORATION",
    "GENERAL",
}

INDICATOR_NAMES = (
    "Attendance",
    "Formative Assessment",
    "Assignment Submission",
    "LMS Engagement",
    "Academic Preparedness",
    "Peer Collaboration",
)


def _dashboard_student(student):
    result = student.latest_risk_result()
    if result is None:
        return None

    level = result.risk_level.upper()
    if level not in {"RED", "YELLOW", "GREEN"}:
        return None

    risk_components = (
        result.attendance_risk,
        result.marks_risk,
        result.assignment_risk,
        result.lms_risk,
        result.preparedness_risk,
        result.collaboration_risk,
    )
    return {
        "student": {
            "student_id": student.student_id,
            "full_name": student.full_name,
            "roll_no": student.roll_no,
        },
        "level": level,
        "score": round(result.risk_score),
        "reasons": [
            reason.message
            for reason in result.reasons
            if reason.factor in THRESHOLD_REASON_FACTORS
        ],
        "indicators": [
            {
                "name": name,
                "value": round(max(0.0, min(100.0, 100.0 - (risk or 0.0)))),
                "unit": "%",
            }
            for name, risk in zip(INDICATOR_NAMES, risk_components)
        ],
    }


@dashboard_bp.route("/dashboard")
@login_required
@teacher_or_admin_required
def index():
    sections_query = Section.query.filter_by(active=True)
    if current_user.role == "teacher":
        sections_query = sections_query.filter_by(teacher_id=current_user.id)
    sections = sections_query.order_by(Section.section_name).all()
    requested_section_id = request.args.get("section_id", type=int)
    if requested_section_id is not None and not any(
        section.section_id == requested_section_id for section in sections
    ):
        abort(403)
    current_section = next(
        (
            section
            for section in sections
            if section.section_id == requested_section_id
        ),
        sections[0] if sections else None,
    )

    summary = {
        "total": 0,
        "red": 0,
        "yellow": 0,
        "green": 0,
        "red_pct": 0,
        "yellow_pct": 0,
        "green_pct": 0,
        "unscored": 0,
    }
    students_data = []

    if current_section is not None:
        students = (
            Student.query.filter_by(section_id=current_section.section_id, active=True)
            .order_by(Student.roll_no.asc())
            .all()
        )
        students_data = []
        for student in students:
            dashboard_student = _dashboard_student(student)
            if dashboard_student is not None:
                students_data.append(dashboard_student)
        summary_counts = Counter(student["level"] for student in students_data)
        summary.update(
            {
                "total": len(students),
                "red": summary_counts["RED"],
                "yellow": summary_counts["YELLOW"],
                "green": summary_counts["GREEN"],
                "unscored": len(students) - len(students_data),
            }
        )
        if students:
            summary["red_pct"] = round(summary["red"] / len(students) * 100)
            summary["yellow_pct"] = round(summary["yellow"] / len(students) * 100)
            summary["green_pct"] = round(summary["green"] / len(students) * 100)

    filter_level = request.args.get("level", "ALL").upper()
    if filter_level not in {"ALL", "RED", "YELLOW", "GREEN"}:
        filter_level = "ALL"
    search_q = request.args.get("q", "").strip()
    sort_by = request.args.get("sort", "risk_desc")
    if sort_by not in {"risk_desc", "risk_asc", "roll_asc", "name_asc"}:
        sort_by = "risk_desc"

    students_data = [
        student
        for student in students_data
        if (filter_level == "ALL" or student["level"] == filter_level)
        and (
            not search_q
            or search_q.casefold() in student["student"]["full_name"].casefold()
            or search_q.casefold() in student["student"]["roll_no"].casefold()
        )
    ]
    sort_keys = {
        "risk_desc": lambda student: (-student["score"], student["student"]["roll_no"]),
        "risk_asc": lambda student: (student["score"], student["student"]["roll_no"]),
        "roll_asc": lambda student: student["student"]["roll_no"],
        "name_asc": lambda student: student["student"]["full_name"].casefold(),
    }
    students_data.sort(key=sort_keys[sort_by])

    return render_template(
        "dashboard/index.html",
        sections=sections,
        current_section=current_section,
        summary=summary,
        filter_level=filter_level,
        search_q=search_q,
        sort_by=sort_by,
        students_data=students_data,
    )
