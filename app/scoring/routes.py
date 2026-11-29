"""
Scoring Configuration Blueprint
Implements Process 3.1 (Figure 4.4):
- Manage Scoring Settings (Weights, Red/Yellow thresholds, Reason cutoffs)
- Manual or automated risk scoring execution
"""

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required
from app.extensions import db
from app.security import get_current_user, log_audit, verify_section_access
from app.scoring.forms import RiskConfigForm
from app.scoring.engine import get_or_create_risk_config, recalculate_section_risks

scoring_bp = Blueprint("scoring", __name__, url_prefix="/scoring")


@scoring_bp.route("/sections/<int:section_id>/settings", methods=["GET", "POST"])
@login_required
def scoring_settings(section_id: int):
    """View and update risk weights and diagnostic thresholds."""
    section = verify_section_access(section_id)
    config = get_or_create_risk_config(section_id)
    form = RiskConfigForm(obj=config)

    if form.validate_on_submit():
        config.w_attendance = form.w_attendance.data
        config.w_marks = form.w_marks.data
        config.w_assignment = form.w_assignment.data
        config.w_lms = form.w_lms.data or 0.0
        config.w_preparedness = form.w_preparedness.data or 0.0
        config.w_collaboration = form.w_collaboration.data or 0.0
        config.include_extended_indicators = bool(form.include_extended_indicators.data)

        config.red_threshold = form.red_threshold.data
        config.yellow_threshold = form.yellow_threshold.data

        config.min_attendance_pct = form.min_attendance_pct.data
        config.max_consecutive_absences = form.max_consecutive_absences.data or 3
        config.max_attendance_velocity_drop = form.max_attendance_velocity_drop.data or 25.0

        config.min_marks_pct = form.min_marks_pct.data
        config.max_formative_lag_days = form.max_formative_lag_days.data or 5.0

        config.min_assignment_pct = form.min_assignment_pct.data
        config.max_late_missing_submissions = form.max_late_missing_submissions.data or 2

        config.max_lms_inactivity_days = form.max_lms_inactivity_days.data or 7
        config.min_forum_responses = form.min_forum_responses.data if form.min_forum_responses.data is not None else 2

        config.min_prerequisite_grade = (
            form.min_prerequisite_grade.data
            if form.min_prerequisite_grade.data is not None
            else 2.0
        )
        config.min_diagnostic_score = form.min_diagnostic_score.data or 50.0

        config.min_peer_contribution_pct = form.min_peer_contribution_pct.data or 10.0
        config.min_collaboration_score = form.min_collaboration_score.data or 50.0

        db.session.commit()
        count = recalculate_section_risks(section_id)

        log_audit(
            get_current_user().teacher_id,
            "SCORING_CONFIG_UPDATED",
            f"section_id={section_id}",
            f"6-Domain Weights: {config.w_attendance}/{config.w_marks}/{config.w_assignment}/{config.w_lms}/{config.w_preparedness}/{config.w_collaboration}, Red: {config.red_threshold}"
        )
        flash(f"6-domain scoring rules updated and recalculation completed for {count} students.", "success")
        return redirect(url_for("scoring.scoring_settings", section_id=section_id))

    return render_template(
        "scoring/settings.html",
        section=section,
        config=config,
        form=form
    )


@scoring_bp.route(
    "/sections/<int:section_id>/recalculate",
    methods=["POST"],
    endpoint="recalculate",
)
@login_required
def trigger_recalculate(section_id: int):
    """Recalculate risk scores for all students in section on demand."""
    section = verify_section_access(section_id)
    count = recalculate_section_risks(section_id)

    log_audit(
        get_current_user().teacher_id,
        "MANUAL_RISK_RECALCULATION",
        f"section_id={section_id}",
        f"Recalculated for {count} students"
    )
    flash(f"Risk indicators successfully recalculated for {count} students.", "success")
    return redirect(url_for("dashboard.index", section_id=section_id))
