from datetime import datetime, timezone

from sqlalchemy.orm import synonym

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default="teacher", nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    @property
    def is_active(self) -> bool:
        return self.active

    @is_active.setter
    def is_active(self, value: bool) -> None:
        self.active = value

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    def get_id(self) -> str:
        return str(self.id)

    @property
    def teacher_id(self):
        return self.id


class Section(db.Model):
    __tablename__ = "sections"

    section_id = db.Column(db.Integer, primary_key=True)
    section_name = db.Column(db.String(80), nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    academic_year = db.Column(db.String(20), nullable=False)
    teacher_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    teacher = db.relationship("User", backref="sections", lazy=True)
    is_active = synonym("active")


class Student(db.Model):
    __tablename__ = "students"

    student_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(
        db.Integer,
        db.ForeignKey("sections.section_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    full_name = db.Column(db.String(120), nullable=False)
    roll_no = db.Column(db.String(30), nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)
    prerequisite_gpa = db.Column(db.Float, default=3.0)
    diagnostic_score = db.Column(db.Float, default=70.0)
    credit_completion_pct = db.Column(db.Float, default=90.0)
    repeat_course = db.Column(db.Boolean, default=False)
    lms_inactivity_days = db.Column(db.Integer, default=1)
    forum_responses = db.Column(db.Integer, default=4)
    peer_collaboration_score = db.Column(db.Float, default=80.0)
    shared_contribution_pct = db.Column(db.Float, default=25.0)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    section = db.relationship("Section", backref="students", lazy=True)
    attendance_records = db.relationship(
        "AttendanceRecord", backref="student", lazy=True, cascade="all, delete-orphan"
    )
    marks = db.relationship(
        "MarkRecord", backref="student", lazy=True, cascade="all, delete-orphan"
    )
    submissions = db.relationship(
        "AssignmentSubmission", backref="student", lazy=True, cascade="all, delete-orphan"
    )
    risk_results = db.relationship(
        "RiskResult", backref="student", lazy=True, cascade="all, delete-orphan"
    )

    is_active = synonym("active")

    def latest_risk_result(self):
        return (
            RiskResult.query.filter_by(student_id=self.student_id)
            .order_by(RiskResult.computed_at.desc())
            .first()
        )


class AttendanceRecord(db.Model):
    __tablename__ = "attendance_records"

    attendance_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    att_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False)
    notes = db.Column(db.String(255))


class Assessment(db.Model):
    __tablename__ = "assessments"

    assessment_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(
        db.Integer, db.ForeignKey("sections.section_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    title = db.Column(db.String(120), nullable=False)
    assessment_type = db.Column(db.String(50), nullable=False)
    max_marks = db.Column(db.Float, default=100.0, nullable=False)
    held_on = db.Column(db.Date, nullable=False)
    mark_records = db.relationship(
        "MarkRecord", backref="assessment", lazy=True, cascade="all, delete-orphan"
    )


class MarkRecord(db.Model):
    __tablename__ = "mark_records"
    __table_args__ = (
        db.UniqueConstraint("assessment_id", "student_id", name="uq_mark_assessment_student"),
    )

    mark_id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(
        db.Integer, db.ForeignKey("assessments.assessment_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    marks_obtained = db.Column(db.Float, nullable=False)


class Assignment(db.Model):
    __tablename__ = "assignments"

    assignment_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(
        db.Integer, db.ForeignKey("sections.section_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    title = db.Column(db.String(120), nullable=False)
    max_score = db.Column(db.Float, default=100.0, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    submissions = db.relationship(
        "AssignmentSubmission", backref="assignment", lazy=True, cascade="all, delete-orphan"
    )


class AssignmentSubmission(db.Model):
    __tablename__ = "assignment_submissions"
    __table_args__ = (
        db.UniqueConstraint("assignment_id", "student_id", name="uq_submission_assignment_student"),
    )

    submission_id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(
        db.Integer, db.ForeignKey("assignments.assignment_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    score_obtained = db.Column(db.Float, default=0.0, nullable=False)
    status = db.Column(db.String(30), default="submitted", nullable=False)


class RiskConfig(db.Model):
    __tablename__ = "risk_configs"

    config_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(
        db.Integer, db.ForeignKey("sections.section_id", ondelete="CASCADE"),
        unique=True, nullable=False
    )
    w_attendance = db.Column(db.Float, default=0.25, nullable=False)
    w_marks = db.Column(db.Float, default=0.30, nullable=False)
    w_assignment = db.Column(db.Float, default=0.20, nullable=False)
    w_lms = db.Column(db.Float, default=0.10, nullable=False)
    w_preparedness = db.Column(db.Float, default=0.08, nullable=False)
    w_collaboration = db.Column(db.Float, default=0.07, nullable=False)
    include_extended_indicators = db.Column(db.Boolean, default=True, nullable=False)
    red_threshold = db.Column(db.Float, default=60.0, nullable=False)
    yellow_threshold = db.Column(db.Float, default=35.0, nullable=False)
    min_attendance_pct = db.Column(db.Float, default=75.0, nullable=False)
    max_consecutive_absences = db.Column(db.Integer, default=3, nullable=False)
    max_attendance_velocity_drop = db.Column(db.Float, default=25.0, nullable=False)
    min_marks_pct = db.Column(db.Float, default=50.0, nullable=False)
    max_formative_lag_days = db.Column(db.Float, default=5.0, nullable=False)
    min_practice_entropy = db.Column(db.Float, default=0.35, nullable=False)
    min_assignment_pct = db.Column(db.Float, default=50.0, nullable=False)
    max_late_missing_submissions = db.Column(db.Integer, default=2, nullable=False)
    max_lms_inactivity_days = db.Column(db.Integer, default=7, nullable=False)
    min_forum_responses = db.Column(db.Integer, default=2, nullable=False)
    min_prerequisite_grade = db.Column(db.Float, default=2.0, nullable=False)
    min_diagnostic_score = db.Column(db.Float, default=50.0, nullable=False)
    min_peer_contribution_pct = db.Column(db.Float, default=10.0, nullable=False)
    min_collaboration_score = db.Column(db.Float, default=50.0, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)


class RiskResult(db.Model):
    __tablename__ = "risk_results"

    result_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    config_id = db.Column(
        db.Integer, db.ForeignKey("risk_configs.config_id", ondelete="CASCADE"),
        nullable=False
    )
    risk_score = db.Column(db.Float, nullable=False)
    risk_level = db.Column(db.String(20), nullable=False)
    attendance_risk = db.Column(db.Float, nullable=False)
    marks_risk = db.Column(db.Float, nullable=False)
    assignment_risk = db.Column(db.Float, nullable=False)
    lms_risk = db.Column(db.Float, default=0.0, nullable=False)
    preparedness_risk = db.Column(db.Float, default=0.0, nullable=False)
    collaboration_risk = db.Column(db.Float, default=0.0, nullable=False)
    nb_prediction = db.Column(db.String(30), default="Not At-Risk", nullable=False)
    shap_base_val = db.Column(db.Float, default=0.0)
    shap_att_val = db.Column(db.Float, default=0.0)
    shap_marks_val = db.Column(db.Float, default=0.0)
    shap_asg_val = db.Column(db.Float, default=0.0)
    shap_lms_val = db.Column(db.Float, default=0.0)
    shap_prep_val = db.Column(db.Float, default=0.0)
    shap_peer_val = db.Column(db.Float, default=0.0)
    shap_driver = db.Column(db.String(120), default="Balanced Profile")
    counterfactual_recourse = db.Column(db.Text)
    computed_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    reasons = db.relationship(
        "RiskReason", backref="risk_result", lazy=True, cascade="all, delete-orphan"
    )


class RiskReason(db.Model):
    __tablename__ = "risk_reasons"

    reason_id = db.Column(db.Integer, primary_key=True)
    result_id = db.Column(
        db.Integer, db.ForeignKey("risk_results.result_id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    factor = db.Column(db.String(50), nullable=False)
    message = db.Column(db.String(255), nullable=False)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    log_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = db.Column(db.String(50), nullable=False)
    resource = db.Column(db.String(100), nullable=False)
    ip_address = db.Column(db.String(45), nullable=True)
    details = db.Column(db.String(255), nullable=True)
    timestamp = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)
