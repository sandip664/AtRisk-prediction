"""
Reports & Data Export Blueprint
Implements Process 5.0 (Figure 4.2):
- Generates targeted At-Risk Intervention Reports for teachers.
- Exports CSV with strict defense against CSV formula / DDE injection.
"""

import csv
import io
from datetime import datetime, timezone
from flask import (
    Blueprint,
    render_template,
    Response,
)
from flask_login import login_required
from app.security import get_current_user, log_audit, sanitize_csv_value, verify_section_access
from app.models import Student

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


@reports_bp.route("/sections/<int:section_id>")
@login_required
def at_risk_report(section_id: int):
    """
    Process 5.0: Generate At-Risk Report.
    Displays all flagged students (RED & YELLOW risk levels) along with
    their specific causes and recommended intervention actions.
    """
    section = verify_section_access(section_id)
    students = (
        Student.query.filter_by(section_id=section_id, is_active=True)
        .order_by(Student.roll_no.asc())
        .all()
    )

    flagged_students = []
    for s in students:
        latest = s.latest_risk_result()
        if latest and latest.risk_level in ("RED", "YELLOW"):
            reasons = [r.message for r in latest.reasons]

            # Educational intervention recommendation logic across all 6 domains
            interventions = []
            if (latest.attendance_risk or 0.0) >= 30.0:
                interventions.append("Parent communication regarding attendance pattern & absence tracking")
            if (latest.marks_risk or 0.0) >= 40.0:
                interventions.append("Remedial instruction / formative pacing tutoring before final exams")
            if (latest.assignment_risk or 0.0) >= 30.0:
                interventions.append("Academic counseling on assignment deadlines & procrastination reduction")
            if (latest.lms_risk or 0.0) >= 30.0:
                interventions.append("LMS engagement check-in: digital resource access & discussion forum participation")
            if (latest.preparedness_risk or 0.0) >= 30.0:
                interventions.append("Foundational diagnostic support addressing prerequisite knowledge gaps")
            if (latest.collaboration_risk or 0.0) >= 30.0:
                interventions.append("Peer study group restructuring & collaborative accountability pairing")
            if not interventions:
                interventions.append("General teacher check-in & progress review")

            flagged_students.append({
                "student": s,
                "result": latest,
                "score": latest.risk_score,
                "level": latest.risk_level,
                "nb_prediction": latest.nb_prediction,
                "shap_driver": latest.shap_driver or "Balanced",
                "counterfactual_recourse": latest.counterfactual_recourse or "",
                "shap_base_val": latest.shap_base_val or 0.0,
                "shap_att_val": latest.shap_att_val or 0.0,
                "shap_marks_val": latest.shap_marks_val or 0.0,
                "shap_asg_val": latest.shap_asg_val or 0.0,
                "shap_lms_val": latest.shap_lms_val or 0.0,
                "shap_prep_val": latest.shap_prep_val or 0.0,
                "shap_peer_val": latest.shap_peer_val or 0.0,
                "attendance_risk": latest.attendance_risk or 0.0,
                "marks_risk": latest.marks_risk or 0.0,
                "assignment_risk": latest.assignment_risk or 0.0,
                "lms_risk": latest.lms_risk or 0.0,
                "preparedness_risk": latest.preparedness_risk or 0.0,
                "collaboration_risk": latest.collaboration_risk or 0.0,
                "reasons": reasons,
                "interventions": interventions
            })

    # Sort flagged students with highest risk first
    flagged_students.sort(key=lambda x: x["score"], reverse=True)

    log_audit(
        get_current_user().teacher_id,
        "REPORT_GENERATED",
        f"section_id={section_id}",
        f"Flagged students count: {len(flagged_students)}"
    )

    return render_template(
        "reports/report.html",
        section=section,
        flagged_students=flagged_students,
        report_timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    )


@reports_bp.route("/sections/<int:section_id>/export/csv")
@login_required
def export_csv(section_id: int):
    """
    Sub-process 5.0: Export At-Risk CSV.
    Hardened against CSV Formula Injection (DDE injection).
    """
    section = verify_section_access(section_id)
    students = (
        Student.query.filter_by(section_id=section_id, is_active=True)
        .order_by(Student.roll_no.asc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

    # Header Row
    writer.writerow([
        sanitize_csv_value("Roll Number"),
        sanitize_csv_value("Student Name"),
        sanitize_csv_value("Section"),
        sanitize_csv_value("Subject"),
        sanitize_csv_value("Risk Score (%)"),
        sanitize_csv_value("Risk Level"),
        sanitize_csv_value("Naive Bayes Prediction"),
        sanitize_csv_value("SHAP Primary Driver"),
        sanitize_csv_value("Actionable Counterfactual Recourse"),
        sanitize_csv_value("SHAP Base Risk (%)"),
        sanitize_csv_value("SHAP Att Impact phi (%)"),
        sanitize_csv_value("SHAP Marks Impact phi (%)"),
        sanitize_csv_value("SHAP Asg Impact phi (%)"),
        sanitize_csv_value("SHAP LMS Impact phi (%)"),
        sanitize_csv_value("SHAP Prep Impact phi (%)"),
        sanitize_csv_value("SHAP Peer Impact phi (%)"),
        sanitize_csv_value("Attendance Risk (%)"),
        sanitize_csv_value("Formative Assessment Risk (%)"),
        sanitize_csv_value("Coursework Risk (%)"),
        sanitize_csv_value("LMS Engagement Risk (%)"),
        sanitize_csv_value("Academic Preparedness Risk (%)"),
        sanitize_csv_value("Peer Collaboration Risk (%)"),
        sanitize_csv_value("Diagnostic Flag Reasons"),
    ])

    for s in students:
        latest = s.latest_risk_result()
        if latest:
            reasons_str = "; ".join([r.message for r in latest.reasons])
            writer.writerow([
                sanitize_csv_value(s.roll_no),
                sanitize_csv_value(s.full_name),
                sanitize_csv_value(section.section_name),
                sanitize_csv_value(section.subject_name),
                sanitize_csv_value(f"{latest.risk_score:.1f}"),
                sanitize_csv_value(latest.risk_level),
                sanitize_csv_value(latest.nb_prediction),
                sanitize_csv_value(latest.shap_driver or "Balanced"),
                sanitize_csv_value(latest.counterfactual_recourse or "On Track"),
                sanitize_csv_value(f"{(latest.shap_base_val or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.shap_att_val or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.shap_marks_val or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.shap_asg_val or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.shap_lms_val or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.shap_prep_val or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.shap_peer_val or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.attendance_risk or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.marks_risk or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.assignment_risk or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.lms_risk or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.preparedness_risk or 0.0):.1f}"),
                sanitize_csv_value(f"{(latest.collaboration_risk or 0.0):.1f}"),
                sanitize_csv_value(reasons_str),
            ])

    filename = f"academic_risk_report_sec_{section.section_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    log_audit(
        get_current_user().teacher_id,
        "REPORT_EXPORTED_CSV",
        f"section_id={section_id}",
        filename
    )

    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    return response
