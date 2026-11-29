"""
Scoring Settings Form
Allows teachers to configure weights, risk boundaries, and reason thresholds
across all 6 operationalized indicator domains (Proposal Table 1).
"""

from flask_wtf import FlaskForm
from wtforms import FloatField, IntegerField, BooleanField, SubmitField
from wtforms.validators import DataRequired, NumberRange, ValidationError, Optional


class RiskConfigForm(FlaskForm):
    """6-Domain Scoring Rules and Thresholds Configuration Form"""

    # Domains 1-3: Core Register Indicators
    w_attendance = FloatField(
        "Domain 1: Attendance Trajectories Weight",
        default=0.25,
        validators=[
            DataRequired(),
            NumberRange(min=0.0, max=1.0, message="Weight must be between 0.0 and 1.0")
        ]
    )
    w_marks = FloatField(
        "Domain 2: Formative Assessment Pacing Weight",
        default=0.30,
        validators=[
            DataRequired(),
            NumberRange(min=0.0, max=1.0, message="Weight must be between 0.0 and 1.0")
        ]
    )
    w_assignment = FloatField(
        "Domain 3: Assignment Behaviors Weight",
        default=0.20,
        validators=[
            DataRequired(),
            NumberRange(min=0.0, max=1.0, message="Weight must be between 0.0 and 1.0")
        ]
    )

    # Domains 4-6: Extended Indicators
    w_lms = FloatField(
        "Domain 4: LMS & Digital Resource Weight",
        default=0.10,
        validators=[
            Optional(),
            NumberRange(min=0.0, max=1.0, message="Weight must be between 0.0 and 1.0")
        ]
    )
    w_preparedness = FloatField(
        "Domain 5: Academic Preparedness Weight",
        default=0.08,
        validators=[
            Optional(),
            NumberRange(min=0.0, max=1.0, message="Weight must be between 0.0 and 1.0")
        ]
    )
    w_collaboration = FloatField(
        "Domain 6: Peer Collaboration Weight",
        default=0.07,
        validators=[
            Optional(),
            NumberRange(min=0.0, max=1.0, message="Weight must be between 0.0 and 1.0")
        ]
    )
    include_extended_indicators = BooleanField(
        "Include Extended Indicators in Scoring",
        default=True,
    )

    # Traffic Light Boundaries
    red_threshold = FloatField(
        "High Risk (Red) Threshold",
        default=60.0,
        validators=[
            DataRequired(),
            NumberRange(min=1.0, max=100.0, message="Must be between 1 and 100")
        ]
    )
    yellow_threshold = FloatField(
        "Moderate Risk (Yellow) Threshold",
        default=35.0,
        validators=[
            DataRequired(),
            NumberRange(min=1.0, max=100.0, message="Must be between 1 and 100")
        ]
    )

    # Domain 1 Thresholds
    min_attendance_pct = FloatField(
        "Minimum Overall Attendance (%)",
        default=75.0,
        validators=[
            DataRequired(),
            NumberRange(min=10.0, max=100.0, message="Must be between 10% and 100%")
        ]
    )
    max_consecutive_absences = IntegerField(
        "Consecutive Absences Trigger",
        default=3,
        validators=[DataRequired(), NumberRange(min=1, max=10)]
    )
    max_attendance_velocity_drop = FloatField(
        "Max Allowed Velocity Drop (%)",
        default=25.0,
        validators=[DataRequired(), NumberRange(min=5.0, max=80.0)]
    )

    # Domain 2 Thresholds
    min_marks_pct = FloatField(
        "Minimum Passing Marks (%)",
        default=50.0,
        validators=[
            DataRequired(),
            NumberRange(min=10.0, max=100.0, message="Must be between 10% and 100%")
        ]
    )
    max_formative_lag_days = FloatField(
        "Max Formative Lag (Days)",
        default=5.0,
        validators=[DataRequired(), NumberRange(min=1.0, max=30.0)]
    )

    # Domain 3 Thresholds
    min_assignment_pct = FloatField(
        "Minimum Expected Assignment Score (%)",
        default=50.0,
        validators=[
            DataRequired(),
            NumberRange(min=10.0, max=100.0, message="Must be between 10% and 100%")
        ]
    )
    max_late_missing_submissions = IntegerField(
        "Max Allowed Late/Missing Deliverables",
        default=2,
        validators=[DataRequired(), NumberRange(min=1, max=10)]
    )

    # Domain 4 Thresholds
    max_lms_inactivity_days = IntegerField(
        "Max Continuous LMS Inactivity (Days)",
        default=7,
        validators=[DataRequired(), NumberRange(min=1, max=30)]
    )
    min_forum_responses = IntegerField(
        "Minimum Forum Contributions (Posts/Replies)",
        default=2,
        validators=[DataRequired(), NumberRange(min=0, max=50)]
    )

    # Domain 5 Thresholds
    min_prerequisite_grade = FloatField(
        "Minimum Prerequisite GPA (0.0-4.0)",
        default=2.0,
        validators=[DataRequired(), NumberRange(min=0.0, max=4.0)]
    )
    min_diagnostic_score = FloatField(
        "Minimum Week-1 Diagnostic Score (%)",
        default=50.0,
        validators=[DataRequired(), NumberRange(min=10.0, max=100.0)]
    )

    # Domain 6 Thresholds
    min_peer_contribution_pct = FloatField(
        "Minimum Shared Project Contribution (%)",
        default=10.0,
        validators=[DataRequired(), NumberRange(min=5.0, max=50.0)]
    )
    min_collaboration_score = FloatField(
        "Minimum Teamwork Rubric Score (%)",
        default=50.0,
        validators=[DataRequired(), NumberRange(min=10.0, max=100.0)]
    )

    submit = SubmitField("Save 6-Domain Scoring Rules")

    def validate_red_threshold(self, field):
        if self.yellow_threshold.data and field.data <= self.yellow_threshold.data:
            raise ValidationError("Red (high risk) threshold must be strictly greater than Yellow threshold.")
