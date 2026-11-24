from flask import Blueprint, flash, redirect, render_template, url_for


scoring_bp = Blueprint("scoring", __name__)


@scoring_bp.route("/scoring-settings")
def settings():
    return render_template(
        "placeholder.html",
        page_title="Scoring Rules",
        page_message="Risk thresholds and indicator weights can be configured here in a future update.",
    )


@scoring_bp.route("/recalculate", methods=["POST"])
def recalculate():
    flash("Recalculation is not connected to a scoring engine yet.", "info")
    return redirect(url_for("dashboard.index"))
