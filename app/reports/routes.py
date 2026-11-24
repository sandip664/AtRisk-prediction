from flask import Blueprint, render_template


reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/at-risk-report")
def at_risk_report():
    return render_template(
        "placeholder.html",
        page_title="At-Risk Report",
        page_message="Detailed diagnostics and report export will be available here soon.",
    )
