from collections import Counter, defaultdict

from flask import Blueprint, render_template, request

from app.models import Section, Student
from app.security import teacher_or_admin_required


dashboard_bp = Blueprint("dashboard", __name__)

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
    shap_values = (
        result.shap_att_val,
        result.shap_marks_val,
        result.shap_asg_val,
        result.shap_lms_val,
        result.shap_prep_val,
        result.shap_peer_val,
    )
    impact = round(max(0.0, *(value or 0.0 for value in shap_values)))

    return {
        "student": {
            "student_id": student.student_id,
            "full_name": student.full_name,
            "roll_no": student.roll_no,
        },
        "level": level,
        "score": round(result.risk_score),
        "reasons": [reason.message for reason in result.reasons],
        "indicators": [
            {
                "name": name,
                "value": round(max(0.0, min(100.0, 100.0 - (risk or 0.0)))),
                "unit": "%",
            }
            for name, risk in zip(INDICATOR_NAMES, risk_components)
        ],
        "result": {
            "nb_prediction": result.nb_prediction,
            "shap_driver": result.shap_driver,
            "shap_impact": impact,
            "counterfactual_recourse": result.counterfactual_recourse or "",
        },
    }


@dashboard_bp.route("/dashboard")
@teacher_or_admin_required
def index():
    sections = (
        Section.query.filter_by(active=True)
        .order_by(Section.section_name)
        .all()
    )
    requested_section_id = request.args.get("section_id", type=int)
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
        "top_global_driver": None,
        "global_top_impact": 0,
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
        driver_counts = Counter(
            student["result"]["shap_driver"]
            for student in students_data
            if student["level"] != "GREEN" and student["result"]["shap_driver"]
        )
        driver_impacts = defaultdict(list)
        for student in students_data:
            driver = student["result"]["shap_driver"]
            if student["level"] != "GREEN" and driver:
                driver_impacts[driver].append(student["result"]["shap_impact"])

        top_global_driver = driver_counts.most_common(1)[0][0] if driver_counts else None
        summary.update(
            {
                "total": len(students),
                "red": summary_counts["RED"],
                "yellow": summary_counts["YELLOW"],
                "green": summary_counts["GREEN"],
                "top_global_driver": top_global_driver,
                "global_top_impact": (
                    round(
                        sum(driver_impacts[top_global_driver])
                        / len(driver_impacts[top_global_driver])
                    )
                    if top_global_driver
                    else 0
                ),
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
