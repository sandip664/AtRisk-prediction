"""
Database Models Module
Implements the 11 entities designed in Figure 4.6 (ER Diagram) plus AuditLog table.
Parameterized and foreign-key enforced for data integrity and SQL injection immunity.
"""

from datetime import datetime, timezone
from app.extensions import db


def utc_now():
    """Return current timestamp in UTC."""
    return datetime.now(timezone.utc)


class Teacher(db.Model):
    """Teacher / Staff Entity (Figure 4.6)"""
    __tablename__ = "teachers"

    teacher_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="teacher", nullable=False)  # 'teacher', 'admin'
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    # Relationships
    sections = db.relationship("ClassSection", backref="teacher", lazy=True, cascade="all, delete-orphan")
    audit_logs = db.relationship("AuditLog", backref="teacher", lazy=True)

    def is_admin(self) -> bool:
        return self.role == "admin"

    def to_dict(self):
        return {
            "teacher_id": self.teacher_id,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ClassSection(db.Model):
    """Class Section Entity (Figure 4.6)"""
    __tablename__ = "class_sections"

    section_id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.teacher_id", ondelete="CASCADE"), nullable=False, index=True)
    section_name = db.Column(db.String(80), nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    academic_year = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    # Relationships
    students = db.relationship("Student", backref="section", lazy=True, cascade="all, delete-orphan")
    assessments = db.relationship("Assessment", backref="section", lazy=True, cascade="all, delete-orphan")
    assignments = db.relationship("Assignment", backref="section", lazy=True, cascade="all, delete-orphan")
    risk_config = db.relationship("RiskConfig", uselist=False, backref="section", lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "section_id": self.section_id,
            "teacher_id": self.teacher_id,
            "section_name": self.section_name,
            "subject_name": self.subject_name,
            "academic_year": self.academic_year,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Student(db.Model):
    """Student Entity (Figure 4.6)"""
    __tablename__ = "students"

    student_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("class_sections.section_id", ondelete="CASCADE"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    roll_no = db.Column(db.String(30), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    # Tier 2 Extended Indicators (Proposal Table 1)
    prerequisite_gpa = db.Column(db.Float, default=75.0, nullable=True)      # Domain 5: Prerequisite grade %
    diagnostic_score = db.Column(db.Float, default=70.0, nullable=True)      # Domain 5: Diagnostic pre-test %
    credit_completion_pct = db.Column(db.Float, default=90.0, nullable=True) # Domain 5: Credit completion ratio %
    repeat_course = db.Column(db.Boolean, default=False, nullable=True)       # Domain 5: Repeat course flag

    lms_inactivity_days = db.Column(db.Integer, default=1, nullable=True)    # Domain 4: Inactivity interval (lambda)
    forum_responses = db.Column(db.Integer, default=4, nullable=True)        # Domain 4: Discussion forum depth

    peer_collaboration_score = db.Column(db.Float, default=80.0, nullable=True) # Domain 6: Peer review / rubric %
    shared_contribution_pct = db.Column(db.Float, default=25.0, nullable=True)  # Domain 6: Shared project contribution %

    # Relationships
    attendance_records = db.relationship("AttendanceRecord", backref="student", lazy=True, cascade="all, delete-orphan")
    marks = db.relationship("MarkRecord", backref="student", lazy=True, cascade="all, delete-orphan")
    submissions = db.relationship("AssignmentSubmission", backref="student", lazy=True, cascade="all, delete-orphan")
    risk_results = db.relationship("RiskResult", backref="student", lazy=True, cascade="all, delete-orphan")

    def latest_risk_result(self):
        return (
            RiskResult.query.filter_by(student_id=self.student_id)
            .order_by(RiskResult.computed_at.desc())
            .first()
        )

    def to_dict(self):
        latest = self.latest_risk_result()
        return {
            "student_id": self.student_id,
            "section_id": self.section_id,
            "full_name": self.full_name,
            "roll_no": self.roll_no,
            "is_active": self.is_active,
            "risk_score": latest.risk_score if latest else None,
            "risk_level": latest.risk_level if latest else "UNCLASSIFIED",
            "tier2_indicators": {
                "prerequisite_gpa": self.prerequisite_gpa if self.prerequisite_gpa is not None else 75.0,
                "diagnostic_score": self.diagnostic_score if self.diagnostic_score is not None else 70.0,
                "credit_completion_pct": self.credit_completion_pct if self.credit_completion_pct is not None else 90.0,
                "repeat_course": bool(self.repeat_course),
                "lms_inactivity_days": self.lms_inactivity_days if self.lms_inactivity_days is not None else 1,
                "forum_responses": self.forum_responses if self.forum_responses is not None else 4,
                "peer_collaboration_score": self.peer_collaboration_score if self.peer_collaboration_score is not None else 80.0,
                "shared_contribution_pct": self.shared_contribution_pct if self.shared_contribution_pct is not None else 25.0,
            }
        }


class AttendanceRecord(db.Model):
    """Attendance Record Entity (Figure 4.6)"""
    __tablename__ = "attendance_records"

    attendance_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False, index=True)
    att_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False)  # 'present', 'absent', 'late', 'excused'
    notes = db.Column(db.String(255), nullable=True)


class Assessment(db.Model):
    """Assessment Entity (Figure 4.6)"""
    __tablename__ = "assessments"

    assessment_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("class_sections.section_id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    assessment_type = db.Column(db.String(50), nullable=False)  # 'class_test', 'midterm', 'terminal', 'quiz'
    max_marks = db.Column(db.Float, default=100.0, nullable=False)
    held_on = db.Column(db.Date, nullable=False)

    # Relationships
    mark_records = db.relationship("MarkRecord", backref="assessment", lazy=True, cascade="all, delete-orphan")


class MarkRecord(db.Model):
    """Mark Record Entity (Figure 4.6)"""
    __tablename__ = "mark_records"

    mark_id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey("assessments.assessment_id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False, index=True)
    marks_obtained = db.Column(db.Float, nullable=False)


class Assignment(db.Model):
    """Assignment Entity (Figure 4.6)"""
    __tablename__ = "assignments"

    assignment_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("class_sections.section_id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    max_score = db.Column(db.Float, default=100.0, nullable=False)
    due_date = db.Column(db.Date, nullable=False)

    # Relationships
    submissions = db.relationship("AssignmentSubmission", backref="assignment", lazy=True, cascade="all, delete-orphan")


class AssignmentSubmission(db.Model):
    """Assignment Submission Entity (Figure 4.6)"""
    __tablename__ = "assignment_submissions"

    submission_id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignments.assignment_id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False, index=True)
    score_obtained = db.Column(db.Float, default=0.0, nullable=False)
    status = db.Column(db.String(30), default="submitted", nullable=False)  # 'submitted', 'late', 'missing', 'pending'


class RiskConfig(db.Model):
    """Risk Configuration Entity (Figure 4.6)"""
    __tablename__ = "risk_configs"

    config_id = db.Column(db.Integer, primary_key=True)
    section_id = db.Column(db.Integer, db.ForeignKey("class_sections.section_id", ondelete="CASCADE"), unique=True, nullable=False)

    # 6-Domain Indicator Weights (Sum to 1.0)
    w_attendance = db.Column(db.Float, default=0.25, nullable=False)     # Domain 1: Attendance Trajectories
    w_marks = db.Column(db.Float, default=0.30, nullable=False)          # Domain 2: Formative Assessment Pacing
    w_assignment = db.Column(db.Float, default=0.20, nullable=False)     # Domain 3: Assignment Submission Behaviors
    w_lms = db.Column(db.Float, default=0.10, nullable=False)            # Domain 4: LMS & Digital Resource Utilization
    w_preparedness = db.Column(db.Float, default=0.08, nullable=False)   # Domain 5: Academic Preparedness
    w_collaboration = db.Column(db.Float, default=0.07, nullable=False)  # Domain 6: Peer Collaboration & Social Engagement

    enable_tier2 = db.Column(db.Boolean, default=True, nullable=False)

    red_threshold = db.Column(db.Float, default=60.0, nullable=False)
    yellow_threshold = db.Column(db.Float, default=35.0, nullable=False)

    # Domain 1 Thresholds (Attendance Trajectories)
    min_attendance_pct = db.Column(db.Float, default=75.0, nullable=False)
    max_consecutive_absences = db.Column(db.Integer, default=3, nullable=False)
    max_attendance_velocity_drop = db.Column(db.Float, default=25.0, nullable=False)

    # Domain 2 Thresholds (Formative Assessment Pacing)
    min_marks_pct = db.Column(db.Float, default=50.0, nullable=False)
    max_formative_lag_days = db.Column(db.Float, default=5.0, nullable=False)
    min_practice_entropy = db.Column(db.Float, default=0.35, nullable=False)

    # Domain 3 Thresholds (Assignment Submission Behaviors)
    min_assignment_pct = db.Column(db.Float, default=50.0, nullable=False)
    max_late_missing_submissions = db.Column(db.Integer, default=2, nullable=False)

    # Domain 4 Thresholds (LMS Engagement & Digital Resource Utilization)
    max_lms_inactivity_days = db.Column(db.Integer, default=7, nullable=False)
    min_forum_responses = db.Column(db.Integer, default=2, nullable=False)

    # Domain 5 Thresholds (Academic Preparedness)
    min_prerequisite_grade = db.Column(db.Float, default=50.0, nullable=False)
    min_diagnostic_score = db.Column(db.Float, default=50.0, nullable=False)

    # Domain 6 Thresholds (Peer Collaboration & Social Engagement)
    min_peer_contribution_pct = db.Column(db.Float, default=10.0, nullable=False)
    min_collaboration_score = db.Column(db.Float, default=50.0, nullable=False)

    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    def to_dict(self):
        return {
            "config_id": self.config_id,
            "section_id": self.section_id,
            "w_attendance": self.w_attendance,
            "w_marks": self.w_marks,
            "w_assignment": self.w_assignment,
            "w_lms": self.w_lms,
            "w_preparedness": self.w_preparedness,
            "w_collaboration": self.w_collaboration,
            "enable_tier2": self.enable_tier2,
            "red_threshold": self.red_threshold,
            "yellow_threshold": self.yellow_threshold,
            "min_attendance_pct": self.min_attendance_pct,
            "max_consecutive_absences": self.max_consecutive_absences,
            "max_attendance_velocity_drop": self.max_attendance_velocity_drop,
            "min_marks_pct": self.min_marks_pct,
            "max_formative_lag_days": self.max_formative_lag_days,
            "min_practice_entropy": self.min_practice_entropy,
            "min_assignment_pct": self.min_assignment_pct,
            "max_late_missing_submissions": self.max_late_missing_submissions,
            "max_lms_inactivity_days": self.max_lms_inactivity_days,
            "min_forum_responses": self.min_forum_responses,
            "min_prerequisite_grade": self.min_prerequisite_grade,
            "min_diagnostic_score": self.min_diagnostic_score,
            "min_peer_contribution_pct": self.min_peer_contribution_pct,
            "min_collaboration_score": self.min_collaboration_score,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class RiskResult(db.Model):
    """Risk Result Entity (Figure 4.6)"""
    __tablename__ = "risk_results"

    result_id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False, index=True)
    config_id = db.Column(db.Integer, db.ForeignKey("risk_configs.config_id", ondelete="CASCADE"), nullable=False)
    risk_score = db.Column(db.Float, nullable=False)
    risk_level = db.Column(db.String(20), nullable=False)  # 'RED', 'YELLOW', 'GREEN'
    attendance_risk = db.Column(db.Float, nullable=False)
    marks_risk = db.Column(db.Float, nullable=False)
    assignment_risk = db.Column(db.Float, nullable=False)
    lms_risk = db.Column(db.Float, default=0.0, nullable=False)
    preparedness_risk = db.Column(db.Float, default=0.0, nullable=False)
    collaboration_risk = db.Column(db.Float, default=0.0, nullable=False)
    nb_prediction = db.Column(db.String(30), default="Not At-Risk", nullable=False)
    
    # SHAP (SHapley Additive exPlanations) for all 6 domains
    shap_base_val = db.Column(db.Float, default=0.0, nullable=True)
    shap_att_val = db.Column(db.Float, default=0.0, nullable=True)
    shap_marks_val = db.Column(db.Float, default=0.0, nullable=True)
    shap_asg_val = db.Column(db.Float, default=0.0, nullable=True)
    shap_lms_val = db.Column(db.Float, default=0.0, nullable=True)
    shap_prep_val = db.Column(db.Float, default=0.0, nullable=True)
    shap_peer_val = db.Column(db.Float, default=0.0, nullable=True)
    shap_driver = db.Column(db.String(120), default="Balanced Profile", nullable=True)
    counterfactual_recourse = db.Column(db.Text, nullable=True)
    
    computed_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    # Relationships
    reasons = db.relationship("RiskReason", backref="risk_result", lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "result_id": self.result_id,
            "student_id": self.student_id,
            "risk_score": round(self.risk_score, 1),
            "risk_level": self.risk_level,
            "indicators": {
                "attendance_risk": round(self.attendance_risk, 1),
                "marks_risk": round(self.marks_risk, 1),
                "assignment_risk": round(self.assignment_risk, 1),
                "lms_risk": round(self.lms_risk or 0.0, 1),
                "preparedness_risk": round(self.preparedness_risk or 0.0, 1),
                "collaboration_risk": round(self.collaboration_risk or 0.0, 1),
            },
            "attendance_risk": round(self.attendance_risk, 1),
            "marks_risk": round(self.marks_risk, 1),
            "assignment_risk": round(self.assignment_risk, 1),
            "lms_risk": round(self.lms_risk or 0.0, 1),
            "preparedness_risk": round(self.preparedness_risk or 0.0, 1),
            "collaboration_risk": round(self.collaboration_risk or 0.0, 1),
            "nb_prediction": self.nb_prediction,
            "shap": {
                "base_value": round(self.shap_base_val or 0.0, 1),
                "phi_attendance": round(self.shap_att_val or 0.0, 1),
                "phi_marks": round(self.shap_marks_val or 0.0, 1),
                "phi_assignment": round(self.shap_asg_val or 0.0, 1),
                "phi_lms": round(self.shap_lms_val or 0.0, 1),
                "phi_preparedness": round(self.shap_prep_val or 0.0, 1),
                "phi_collaboration": round(self.shap_peer_val or 0.0, 1),
                "primary_driver": self.shap_driver or "Balanced Profile",
                "counterfactual_recourse": self.counterfactual_recourse or "",
            },
            "shap_driver": self.shap_driver or "Balanced Profile",
            "counterfactual_recourse": self.counterfactual_recourse or "",
            "computed_at": self.computed_at.isoformat() if self.computed_at else None,
            "reasons": [r.to_dict() for r in self.reasons],
        }


class RiskReason(db.Model):
    """Risk Reason Entity (Figure 4.6)"""
    __tablename__ = "risk_reasons"

    reason_id = db.Column(db.Integer, primary_key=True)
    result_id = db.Column(db.Integer, db.ForeignKey("risk_results.result_id", ondelete="CASCADE"), nullable=False, index=True)
    factor = db.Column(db.String(50), nullable=False)  # 'ATTENDANCE', 'FORMATIVE', 'ASSIGNMENT', 'LMS', 'PREPAREDNESS', 'COLLABORATION', 'GENERAL', 'SHAP'
    message = db.Column(db.String(255), nullable=False)

    def to_dict(self):
        return {
            "reason_id": self.reason_id,
            "factor": self.factor,
            "message": self.message,
        }


class AuditLog(db.Model):
    """Security Audit Log Entity"""
    __tablename__ = "audit_logs"

    log_id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("teachers.teacher_id", ondelete="SET NULL"), nullable=True, index=True)
    action = db.Column(db.String(50), nullable=False)
    resource = db.Column(db.String(100), nullable=False)
    ip_address = db.Column(db.String(45), nullable=True)
    details = db.Column(db.String(255), nullable=True)
    timestamp = db.Column(db.DateTime, default=utc_now, nullable=False, index=True)

    def to_dict(self):
        return {
            "log_id": self.log_id,
            "user_id": self.user_id,
            "action": self.action,
            "resource": self.resource,
            "ip_address": self.ip_address,
            "details": self.details,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }
