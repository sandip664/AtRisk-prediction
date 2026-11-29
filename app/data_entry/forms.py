"""
Data Entry Forms
Validation schemas for Student, Attendance, Assessment, and Assignment records.
"""

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FloatField,
    IntegerField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import DataRequired, InputRequired, Length, NumberRange


class StudentForm(FlaskForm):
    """Add / Edit Student Form"""
    full_name = StringField(
        "Student Full Name",
        validators=[
            DataRequired(message="Student name is required."),
            Length(min=2, max=100, message="Name must be 2 to 100 characters.")
        ]
    )
    roll_no = StringField(
        "Roll Number / Student ID",
        validators=[
            DataRequired(message="Roll number is required."),
            Length(min=1, max=30, message="Roll number must be 1 to 30 characters.")
        ]
    )
    submit = SubmitField("Save Student")


class AssessmentForm(FlaskForm):
    """Create Assessment Form"""
    title = StringField(
        "Assessment Title",
        validators=[
            DataRequired(message="Assessment title is required."),
            Length(min=2, max=100)
        ]
    )
    assessment_type = SelectField(
        "Assessment Type",
        choices=[
            ("class_test", "Class Test / Unit Test"),
            ("quiz", "Short Quiz"),
            ("midterm", "Mid-term Examination"),
            ("terminal", "Terminal Assessment"),
        ],
        validators=[DataRequired()]
    )
    max_marks = FloatField(
        "Maximum Marks",
        default=100.0,
        validators=[
            DataRequired(),
            NumberRange(min=1.0, max=500.0, message="Max marks must be between 1 and 500.")
        ]
    )
    held_on = DateField("Date Conducted", validators=[DataRequired()])
    submit = SubmitField("Save Assessment")


class AssignmentForm(FlaskForm):
    """Create Assignment Form"""
    title = StringField(
        "Assignment Title",
        validators=[
            DataRequired(message="Assignment title is required."),
            Length(min=2, max=100)
        ]
    )
    max_score = FloatField(
        "Maximum Score",
        default=100.0,
        validators=[
            DataRequired(),
            NumberRange(min=1.0, max=500.0, message="Max score must be between 1 and 500.")
        ]
    )
    due_date = DateField("Due Date", validators=[DataRequired()])
    submit = SubmitField("Save Assignment")


class AttendanceForm(FlaskForm):
    session_date = DateField("Session Date", validators=[DataRequired()])


class MarkEntryForm(FlaskForm):
    marks_obtained = FloatField(
        "Marks Obtained",
        validators=[InputRequired(), NumberRange(min=0, max=500)],
    )


class AssignmentSubmissionForm(FlaskForm):
    status = SelectField(
        "Submission Status",
        choices=[
            ("submitted", "Submitted (On Time)"),
            ("late", "Submitted (Late)"),
            ("missing", "Missing / Unsubmitted"),
            ("pending", "Pending Review"),
        ],
        validators=[DataRequired()],
    )
    score_obtained = FloatField(
        "Score Obtained",
        validators=[InputRequired(), NumberRange(min=0, max=500)],
    )


class StudentIndicatorsForm(FlaskForm):
    lms_inactivity_days = IntegerField(
        "LMS Inactivity (Days)",
        validators=[InputRequired(), NumberRange(min=0)],
    )
    forum_responses = IntegerField(
        "Forum Responses",
        validators=[InputRequired(), NumberRange(min=0)],
    )
    prerequisite_gpa = FloatField(
        "Prerequisite GPA (0.0-4.0)",
        validators=[InputRequired(), NumberRange(min=0.0, max=4.0)],
    )
    diagnostic_score = FloatField(
        "Diagnostic Score (%)",
        validators=[InputRequired(), NumberRange(min=0.0, max=100.0)],
    )
    credit_completion_pct = FloatField(
        "Credit Completion (%)",
        validators=[InputRequired(), NumberRange(min=0.0, max=100.0)],
    )
    repeat_course = BooleanField("Repeating this course")
    peer_collaboration_score = FloatField(
        "Peer Collaboration Score (%)",
        validators=[InputRequired(), NumberRange(min=0.0, max=100.0)],
    )
    shared_contribution_pct = FloatField(
        "Shared Contribution (%)",
        validators=[InputRequired(), NumberRange(min=0.0, max=100.0)],
    )
    submit = SubmitField("Save & Recompute Risk")
