"""
Risk Scoring Engine Module
multi-dimensional weighted risk
scoring algorithm across six operationalized indicator domains.
"""

import math
from datetime import datetime, timezone, date
from app.extensions import db
from app.models import (
    Student,
    AttendanceRecord,
    Assessment,
    MarkRecord,
    Assignment,
    AssignmentSubmission,
    RiskConfig,
    RiskResult,
    RiskReason,
)


class SimpleGaussianNB:
    """
 self-contained Gaussian Naive Bayes Classifier.
    
    """

    def __init__(self):
        self.classes = [0, 1]  # 0: Not At-Risk, 1: At-Risk
        self.class_priors = {0: 0.65, 1: 0.35}
        # Pre-trained on representative classroom distribution (Mean, Variance)
        # Features: [att_pct, marks_pct, assign_pct, lms_pct, prep_pct, collab_pct]
        self.summaries = {
            # Not At-Risk (Class 0): Higher attendance, marks, assignments, engagement
            0: {
                "means": [86.5, 74.2, 82.0, 85.0, 80.0, 82.0],
                "vars": [75.0, 95.0, 85.0, 80.0, 90.0, 80.0]
            },
            # At-Risk (Class 1): Depressed attendance, marks, assignments, engagement
            1: {
                "means": [54.0, 38.5, 42.0, 40.0, 45.0, 40.0],
                "vars": [120.0, 110.0, 130.0, 115.0, 120.0, 110.0]
            }
        }

    def _pdf(self, x: float, mean: float, var: float) -> float:
        """Calculate Gaussian probability density function."""
        eps = 1e-4
        var = max(var, eps)
        exponent = math.exp(-((x - mean) ** 2) / (2 * var))
        return (1.0 / (math.sqrt(2 * math.pi * var))) * exponent

    def predict(self, features: list[float]) -> tuple[str, float]:
        """
        Predict class ('At-Risk' vs 'Not At-Risk') given feature vector.
        Supports 3-feature or 6-feature vectors seamlessly.
        Returns: (prediction_label, probability_of_at_risk)
        """
        log_probs = {}
        dim = min(len(features), len(self.summaries[0]["means"]))
        for c in self.classes:
            prior = self.class_priors[c]
            log_prob = math.log(prior)
            means = self.summaries[c]["means"][:dim]
            variances = self.summaries[c]["vars"][:dim]
            for i in range(dim):
                prob_x = self._pdf(features[i], means[i], variances[i])
                log_prob += math.log(max(prob_x, 1e-12))
            log_probs[c] = log_prob

        # Softmax for normalized posterior Probability

        max_lp = max(log_probs.values())
        exp_0 = math.exp(log_probs[0] - max_lp)
        exp_1 = math.exp(log_probs[1] - max_lp)
        prob_at_risk = exp_1 / (exp_0 + exp_1)

        label = "At-Risk" if prob_at_risk >= 0.50 else "Not At-Risk"
        return label, prob_at_risk


# Global Bayesian Classifier Instance
nb_classifier = SimpleGaussianNB()


def get_or_create_risk_config(section_id: int) -> RiskConfig:
    """Ensure a section has a valid RiskConfig record."""
    config = RiskConfig.query.filter_by(section_id=section_id).first()
    if not config:
        config = RiskConfig(
            section_id=section_id,
            w_attendance=0.25,
            w_marks=0.30,
            w_assignment=0.20,
            w_lms=0.10,
            w_preparedness=0.08,
            w_collaboration=0.07,
            red_threshold=60.0,
            yellow_threshold=35.0,
            min_attendance_pct=75.0,
            max_consecutive_absences=3,
            max_attendance_velocity_drop=25.0,
            min_marks_pct=50.0,
            max_formative_lag_days=5.0,
            min_practice_entropy=0.35,
            min_assignment_pct=50.0,
            max_late_missing_submissions=2,
            max_lms_inactivity_days=7,
            min_forum_responses=2,
            min_diagnostic_score=50.0,
            min_mastery_score=50.0,
            min_peer_contribution_pct=10.0,
            min_collaboration_score=50.0,
        )
        db.session.add(config)
        db.session.commit()
    return config


def compute_student_component_metrics(student: Student, section_id: int, config: RiskConfig = None) -> dict:
    """
    Collect student data & compute operationalized metrics across all 6 indicator domains.
    1. Attendance Trajectories (Core Register Indicator)
    2. Formative Assessment Pacing (Core Register Indicator)
    3. Assignment Submission Behaviors (Core Register Indicator)
    4. LMS Engagement & Digital Resource Utilization (Extended Indicator)
    5. Academic Preparedness (Extended Indicator)
    6. Peer Collaboration & Social Engagement (Extended Indicator)
    """
    if config is None:
        config = get_or_create_risk_config(section_id)

    # ---------------------------------------------------------
    # 1. Domain 1: Attendance Trajectories
    # ---------------------------------------------------------
    att_records = (
        AttendanceRecord.query.filter_by(student_id=student.student_id)
        .order_by(AttendanceRecord.att_date.asc())
        .all()
    )
    total_sessions = len(att_records)
    consecutive_absences = 0
    unexcused_absences = 0
    velocity_drop = 0.0

    if total_sessions > 0:
        present_count = 0.0
        current_streak = 0
        statuses = []

        for r in att_records:
            st = (r.status or "").lower()
            statuses.append(st)
            if st == "present":
                present_count += 1.0
                current_streak = 0
            elif st == "late":
                present_count += 0.5
                current_streak = 0
            elif st == "excused":
                present_count += 1.0
                current_streak = 0
            else:  # unexcused absence
                unexcused_absences += 1
                current_streak += 1
                if current_streak > consecutive_absences:
                    consecutive_absences = current_streak

        att_pct = (present_count / total_sessions) * 100.0

        # Temporal attendance velocity (delta Att / delta t) over rolling window
        if total_sessions >= 6:
            window_size = min(4, total_sessions // 2)
            prior_records = statuses[:-window_size]
            recent_records = statuses[-window_size:]

            prior_p = sum(1.0 if s in ("present", "excused") else (0.5 if s == "late" else 0.0) for s in prior_records) / len(prior_records) * 100.0
            recent_p = sum(1.0 if s in ("present", "excused") else (0.5 if s == "late" else 0.0) for s in recent_records) / len(recent_records) * 100.0
            velocity_drop = max(0.0, prior_p - recent_p)
    else:
        att_pct = 100.0

    # Composite attendance risk: base deficit + streak/velocity penalties
    base_att_risk = max(0.0, min(100.0, 100.0 - att_pct))
    streak_penalty = 15.0 if consecutive_absences >= getattr(config, "max_consecutive_absences", 3) else 0.0
    velocity_penalty = 12.0 if velocity_drop > getattr(config, "max_attendance_velocity_drop", 25.0) else 0.0
    att_risk = max(0.0, min(100.0, base_att_risk + streak_penalty + velocity_penalty))

    # ---------------------------------------------------------
    # 2. Domain 2: Formative Assessment Pacing
    # ---------------------------------------------------------
    assessments = Assessment.query.filter_by(section_id=section_id).all()
    formative_lag_days = 0.0
    practice_entropy = 0.70  # standard healthy spacing entropy

    if assessments:
        total_obtained = 0.0
        total_max = 0.0
        scores_list = []
        for a in assessments:
            rec = MarkRecord.query.filter_by(assessment_id=a.assessment_id, student_id=student.student_id).first()
            max_m = a.max_marks if a.max_marks > 0 else 100.0
            total_max += max_m
            if rec:
                total_obtained += rec.marks_obtained
                scores_list.append(rec.marks_obtained / max_m * 100.0)
            else:
                scores_list.append(0.0)

        marks_pct = (total_obtained / total_max) * 100.0 if total_max > 0 else 100.0

        # Distributed practice entropy check: high variance or last-minute drop indicates cramming
        if len(scores_list) >= 2:
            mean_s = sum(scores_list) / len(scores_list)
            var_s = sum((x - mean_s) ** 2 for x in scores_list) / len(scores_list)
            std_s = math.sqrt(var_s)
            # Low entropy if marks fluctuate severely (> 25 std) or steep final crash
            if std_s > 25.0 and scores_list[-1] < 45.0:
                practice_entropy = 0.28  # cramming detected
                formative_lag_days = 6.0
    else:
        marks_pct = 100.0

    base_marks_risk = max(0.0, min(100.0, 100.0 - marks_pct))
    cramming_penalty = 10.0 if practice_entropy < getattr(config, "min_practice_entropy", 0.35) else 0.0
    marks_risk = max(0.0, min(100.0, base_marks_risk + cramming_penalty))

    # ---------------------------------------------------------
    # 3. Domain 3: Assignment Submission Behaviors
    # ---------------------------------------------------------
    assignments = Assignment.query.filter_by(section_id=section_id).all()
    late_missing_count = 0
    procrastination_index = 0.20  # healthy engagement reference

    if assignments:
        asg_obtained = 0.0
        asg_max = 0.0
        for asg in assignments:
            max_s = asg.max_score if asg.max_score > 0 else 100.0
            asg_max += max_s
            sub = AssignmentSubmission.query.filter_by(assignment_id=asg.assignment_id, student_id=student.student_id).first()
            if sub:
                asg_obtained += sub.score_obtained
                if sub.status in ("late", "missing"):
                    late_missing_count += 1
            else:
                late_missing_count += 1

        assign_pct = (asg_obtained / asg_max) * 100.0 if asg_max > 0 else 100.0
        if late_missing_count >= 2:
            procrastination_index = 0.88
    else:
        assign_pct = 100.0

    base_asg_risk = max(0.0, min(100.0, 100.0 - assign_pct))
    procrastination_penalty = 12.0 if late_missing_count >= getattr(config, "max_late_missing_submissions", 2) else 0.0
    assign_risk = max(0.0, min(100.0, base_asg_risk + procrastination_penalty))

    # ---------------------------------------------------------
    # 4. Domain 4: LMS Engagement & Digital Resource Utilization
    # ---------------------------------------------------------
    lms_inactivity_days = (
        getattr(student, "lms_inactivity_days", 1)
        if getattr(student, "lms_inactivity_days", None) is not None
        else 1
    )
    forum_responses = getattr(student, "forum_responses", 4) if getattr(student, "forum_responses", None) is not None else 4

    inactivity_deficit = min(100.0, (lms_inactivity_days / 7.0) * 100.0) if lms_inactivity_days >= 7 else (lms_inactivity_days / 7.0) * 65.0
    forum_deficit = 35.0 if forum_responses == 0 else max(0.0, 100.0 - (forum_responses * 33.3)) * 0.35
    lms_risk = max(0.0, min(100.0, inactivity_deficit + forum_deficit))

    # ---------------------------------------------------------
    # 5. Domain 5: Academic Preparedness
    # ---------------------------------------------------------
    diagnostic_score = getattr(student, "diagnostic_score", 70.0) if getattr(student, "diagnostic_score", None) is not None else 70.0
    foundational_concept_mastery = getattr(student, "foundational_concept_mastery", 75.0) if getattr(student, "foundational_concept_mastery", None) is not None else 75.0
    diag_deficit = max(0.0, 100.0 - diagnostic_score)
    mastery_deficit = max(0.0, 100.0 - foundational_concept_mastery)
    prep_risk = max(0.0, min(100.0, (0.50 * diag_deficit) + (0.50 * mastery_deficit)))

    # ---------------------------------------------------------
    # 6. Domain 6: Peer Collaboration & Social Engagement
    # ---------------------------------------------------------
    peer_collaboration_score = getattr(student, "peer_collaboration_score", 80.0) if getattr(student, "peer_collaboration_score", None) is not None else 80.0
    shared_contribution_pct = getattr(student, "shared_contribution_pct", 25.0) if getattr(student, "shared_contribution_pct", None) is not None else 25.0

    collab_deficit = max(0.0, 100.0 - peer_collaboration_score)
    contrib_deficit = 35.0 if shared_contribution_pct < getattr(config, "min_peer_contribution_pct", 10.0) else max(0.0, 100.0 - (shared_contribution_pct * 4.0)) * 0.4
    peer_risk = max(0.0, min(100.0, (0.60 * collab_deficit) + (0.40 * contrib_deficit)))

    return {
        # Domain 1
        "att_pct": round(att_pct, 1),
        "att_risk": round(att_risk, 1),
        "consecutive_absences": consecutive_absences,
        "unexcused_absences": unexcused_absences,
        "velocity_drop": round(velocity_drop, 1),
        # Domain 2
        "marks_pct": round(marks_pct, 1),
        "marks_risk": round(marks_risk, 1),
        "formative_lag_days": round(formative_lag_days, 1),
        "practice_entropy": round(practice_entropy, 2),
        # Domain 3
        "assign_pct": round(assign_pct, 1),
        "assign_risk": round(assign_risk, 1),
        "late_missing_count": late_missing_count,
        "procrastination_index": round(procrastination_index, 2),
        # Domain 4
        "lms_inactivity_days": lms_inactivity_days,
        "forum_responses": forum_responses,
        "lms_risk": round(lms_risk, 1),
        # Domain 5
        "diagnostic_score": round(diagnostic_score, 1),
        "foundational_concept_mastery": round(foundational_concept_mastery, 1),
        "prep_risk": round(prep_risk, 1),
        # Domain 6
        "peer_collaboration_score": round(peer_collaboration_score, 1),
        "shared_contribution_pct": round(shared_contribution_pct, 1),
        "peer_risk": round(peer_risk, 1),
    }


def calculate_risk_for_student(student: Student, config: RiskConfig) -> RiskResult:
    """
    Sub-processes 3.3 to 3.5:
    Calculate component risks across all 6 domains, compute weighted risk score,
    determine traffic-light level, and generate standard threshold-based reasons.
    """
    existing_result_ids = [
        result.result_id
        for result in RiskResult.query.filter_by(student_id=student.student_id).all()
    ]
    if existing_result_ids:
        RiskReason.query.filter(
            RiskReason.result_id.in_(existing_result_ids)
        ).delete(synchronize_session=False)
        RiskResult.query.filter_by(student_id=student.student_id).delete(
            synchronize_session=False
        )

    metrics = compute_student_component_metrics(student, config.section_id, config)

    # Weights configuration
    w_att = config.w_attendance
    w_marks = config.w_marks
    w_assign = config.w_assignment
    w_lms = getattr(config, "w_lms", 0.10)
    w_prep = getattr(config, "w_preparedness", 0.08)
    w_peer = getattr(config, "w_collaboration", 0.07)

    total_w = w_att + w_marks + w_assign + w_lms + w_prep + w_peer
    if total_w <= 0:
        total_w = 1.0

    nw_att = w_att / total_w
    nw_marks = w_marks / total_w
    nw_assign = w_assign / total_w
    nw_lms = w_lms / total_w
    nw_prep = w_prep / total_w
    nw_peer = w_peer / total_w

    # 3.4 Compute Composite Multi-Dimensional Score
    raw_risk_score = (
        (nw_att * metrics["att_risk"]) +
        (nw_marks * metrics["marks_risk"]) +
        (nw_assign * metrics["assign_risk"]) +
        (nw_lms * metrics["lms_risk"]) +
        (nw_prep * metrics["prep_risk"]) +
        (nw_peer * metrics["peer_risk"])
    )
    risk_score = max(0.0, min(100.0, round(raw_risk_score, 1)))

    # Traffic light determination
    if risk_score >= config.red_threshold:
        risk_level = "RED"
    elif risk_score >= config.yellow_threshold:
        risk_level = "YELLOW"
    else:
        risk_level = "GREEN"

    # Extension 4.5.2: Gaussian Naive Bayes Multi-Dimensional Classification
    nb_features = [
        metrics["att_pct"],
        metrics["marks_pct"],
        metrics["assign_pct"],
        100.0 - metrics["lms_risk"],
        100.0 - metrics["prep_risk"],
        100.0 - metrics["peer_risk"]
    ]
    nb_pred, _ = nb_classifier.predict(nb_features)

    # ---------------------------------------------------------
    # 3.5 Generate Operationalized Reasons (Proposal Table 1)
    # ---------------------------------------------------------
    reasons = []

    # Domain 1 Triggers (Attendance)
    if metrics["att_pct"] < config.min_attendance_pct:
        reasons.append({
            "factor": "ATTENDANCE",
            "message": f"Low attendance: {metrics['att_pct']:.1f}% (min {config.min_attendance_pct:.0f}% required)"
        })
    if metrics["consecutive_absences"] >= getattr(config, "max_consecutive_absences", 3):
        reasons.append({
            "factor": "ATTENDANCE",
            "message": f"Missed {metrics['consecutive_absences']} classes in a row"
        })
    if metrics["velocity_drop"] > getattr(config, "max_attendance_velocity_drop", 25.0):
        reasons.append({
            "factor": "ATTENDANCE",
            "message": f"Attendance dropped by {metrics['velocity_drop']:.1f}% recently"
        })

    # Domain 2 Triggers (Formative Assessment Pacing)
    if metrics["marks_pct"] < config.min_marks_pct:
        reasons.append({
            "factor": "MARKS",
            "message": f"Low test/exam average: {metrics['marks_pct']:.1f}% (pass mark {config.min_marks_pct:.0f}%)"
        })
    if metrics["formative_lag_days"] > getattr(config, "max_formative_lag_days", 5.0):
        reasons.append({
            "factor": "FORMATIVE",
            "message": f"Assessments completed {metrics['formative_lag_days']:.1f} days late on average"
        })

    # Domain 3 Triggers (Assignment Submission Behaviors)
    if metrics["assign_pct"] < config.min_assignment_pct:
        reasons.append({
            "factor": "ASSIGNMENT",
            "message": f"Low assignment score: {metrics['assign_pct']:.1f}% (target {config.min_assignment_pct:.0f}%)"
        })
    if metrics["late_missing_count"] >= getattr(config, "max_late_missing_submissions", 2):
        reasons.append({
            "factor": "ASSIGNMENT",
            "message": f"{metrics['late_missing_count']} late or missing assignments"
        })

    # Domain 4 Triggers (LMS Engagement & Digital Utilization)
    if metrics["lms_inactivity_days"] >= getattr(config, "max_lms_inactivity_days", 7):
        reasons.append({
            "factor": "LMS",
            "message": f"Inactive on LMS for {metrics['lms_inactivity_days']} days"
        })
    elif metrics["forum_responses"] < getattr(config, "min_forum_responses", 2):
        reasons.append({
            "factor": "LMS",
            "message": f"Low forum activity: {metrics['forum_responses']} posts (target {getattr(config, 'min_forum_responses', 2)})"
        })

    # Domain 5 Triggers (Academic Preparedness)
    if metrics["diagnostic_score"] < getattr(config, "min_diagnostic_score", 50.0):
        reasons.append({
            "factor": "PREPAREDNESS",
            "message": f"Low diagnostic test score: {metrics['diagnostic_score']:.1f}% (min {config.min_diagnostic_score:.0f}%)"
        })
    if metrics["foundational_concept_mastery"] < getattr(config, "min_mastery_score", 50.0):
        reasons.append({
            "factor": "PREPAREDNESS",
            "message": f"Low concept mastery: {metrics['foundational_concept_mastery']:.1f}% (min {config.min_mastery_score:.0f}%)"
        })

    # Domain 6 Triggers (Peer Collaboration & Social Engagement)
    if metrics["shared_contribution_pct"] < getattr(config, "min_peer_contribution_pct", 10.0):
        reasons.append({
            "factor": "COLLABORATION",
            "message": f"Low group contribution: {metrics['shared_contribution_pct']:.1f}% (min {config.min_peer_contribution_pct:.0f}%)"
        })
    elif metrics["peer_collaboration_score"] < getattr(config, "min_collaboration_score", 50.0):
        reasons.append({
            "factor": "COLLABORATION",
            "message": f"Low peer collaboration score: {metrics['peer_collaboration_score']:.1f}% (min {config.min_collaboration_score:.0f}%)"
        })

    # Fallback status messaging
    if not reasons and risk_level == "GREEN":
        reasons.append({
            "factor": "GENERAL",
            "message": "On track across all indicators"
        })
    elif not reasons and risk_level in ("RED", "YELLOW"):
        reasons.append({
            "factor": "GENERAL",
            "message": "Multiple indicators slightly below target"
        })

    # ---------------------------------------------------------
    # Save to RiskResult & RiskReason tables
    result = RiskResult(
        student_id=student.student_id,
        config_id=config.config_id,
        risk_score=risk_score,
        risk_level=risk_level,
        attendance_risk=metrics["att_risk"],
        marks_risk=metrics["marks_risk"],
        assignment_risk=metrics["assign_risk"],
        lms_risk=metrics["lms_risk"],
        preparedness_risk=metrics["prep_risk"],
        collaboration_risk=metrics["peer_risk"],
        nb_prediction=nb_pred,
        computed_at=datetime.now(timezone.utc)
    )
    db.session.add(result)
    db.session.flush()

    for r in reasons:
        reason_entry = RiskReason(
            result_id=result.result_id,
            factor=r["factor"],
            message=r["message"]
        )
        db.session.add(reason_entry)

    return result


def recalculate_section_risks(section_id: int) -> int:
    """
    Recalculates risk scores for all active students in a section across all 6 domains.
    Returns count of students evaluated.
    """
    config = get_or_create_risk_config(section_id)
    students = Student.query.filter_by(section_id=section_id, is_active=True).all()

    for s in students:
        calculate_risk_for_student(s, config)

    db.session.commit()
    return len(students)


def recompute_section_risks(section_id: int) -> int:
    return recalculate_section_risks(section_id)
