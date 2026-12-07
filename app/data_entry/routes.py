"""
Data Entry Blueprint
Implements Process 2.0 (Figure 4.3):
- 2.1 Manage Student Records
- 2.2 Record Attendance
- 2.3 Record Test Marks
- 2.4 Record Assignment Scores
All routes verify active teacher/admin access to sections and sanitize input.
"""

from datetime import date
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    abort,
)
from flask_login import login_required
from app.extensions import db
from app.security import (
    get_current_user,
    log_audit,
    sanitize_text,
    verify_section_access,
)
from app.models import (
    Student,
    AttendanceRecord,
    Assessment,
    MarkRecord,
    Assignment,
    AssignmentSubmission,
)
from app.data_entry.forms import (
    AssessmentForm,
    AssignmentForm,
    StudentIndicatorsForm,
    StudentForm,
)
from app.scoring.engine import recompute_section_risks, recalculate_section_risks

data_entry_bp = Blueprint("data_entry", __name__, url_prefix="/data")


# ----------------------------------------------------------------------
# 2.1 Manage Student Records
# ----------------------------------------------------------------------

@data_entry_bp.route("/sections/<int:section_id>/students", methods=["GET", "POST"])
@login_required
def students_list(section_id: int):
    """View and add students in the specified class section."""
    section = verify_section_access(section_id)
    form = StudentForm()

    if form.validate_on_submit():
        full_name = sanitize_text(form.full_name.data)
        roll_no = sanitize_text(form.roll_no.data)

        # Check duplicate roll number in same section
        existing = Student.query.filter_by(section_id=section_id, roll_no=roll_no).first()
        if existing:
            flash(f"A student with roll number '{roll_no}' already exists in this section.", "warning")
        else:
            student = Student(
                section_id=section_id,
                full_name=full_name,
                roll_no=roll_no,
                is_active=True
            )
            db.session.add(student)
            db.session.commit()
            recalculate_section_risks(section_id)
            log_audit(
                get_current_user().teacher_id,
                "STUDENT_ADDED",
                f"student_id={student.student_id}",
                f"{full_name} ({roll_no})"
            )
            flash(f"Student '{full_name}' added successfully.", "success")
            return redirect(url_for("data_entry.students_list", section_id=section_id))

    students = Student.query.filter_by(section_id=section_id).order_by(Student.roll_no.asc()).all()
    return render_template(
        "data_entry/students.html",
        section=section,
        students=students,
        form=form
    )


@data_entry_bp.route("/students/<int:student_id>/edit", methods=["POST"])
@login_required
def edit_student(student_id: int):
    """Edit student details."""
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)
    section = verify_section_access(student.section_id)

    full_name = sanitize_text(request.form.get("full_name", ""))
    roll_no = sanitize_text(request.form.get("roll_no", ""))
    is_active = request.form.get("is_active") == "1"

    if not full_name or not roll_no:
        flash("Student name and roll number cannot be empty.", "danger")
        return redirect(url_for("data_entry.students_list", section_id=section.section_id))

    student.full_name = full_name
    student.roll_no = roll_no
    student.is_active = is_active
    db.session.commit()

    recalculate_section_risks(section.section_id)
    log_audit(
        get_current_user().teacher_id,
        "STUDENT_UPDATED",
        f"student_id={student_id}",
        f"Active: {is_active}"
    )
    flash(f"Student '{full_name}' updated successfully.", "success")
    return redirect(url_for("data_entry.students_list", section_id=section.section_id))


@data_entry_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id: int):
    """Delete a student record."""
    student = db.session.get(Student, student_id)
    if not student:
        abort(404)
    section = verify_section_access(student.section_id)
    name = student.full_name

    db.session.delete(student)
    db.session.commit()
    recalculate_section_risks(section.section_id)

    log_audit(
        get_current_user().teacher_id,
        "STUDENT_DELETED",
        f"student_id={student_id}",
        name
    )
    flash(f"Student '{name}' has been deleted.", "info")
    return redirect(url_for("data_entry.students_list", section_id=section.section_id))


# ----------------------------------------------------------------------
# 2.2 Record Attendance
# ----------------------------------------------------------------------

@data_entry_bp.route("/sections/<int:section_id>/attendance", methods=["GET", "POST"])
@login_required
def record_attendance(section_id: int):
    """Batch attendance recording for a given session date."""
    section = verify_section_access(section_id)

    # Date handling
    date_str = request.args.get("date") or request.form.get("date")
    try:
        current_date = date.fromisoformat(date_str) if date_str else date.today()
    except (ValueError, TypeError):
        abort(400, description="Session date must be a valid ISO date.")

    students = Student.query.filter_by(section_id=section_id, is_active=True).order_by(Student.roll_no.asc()).all()

    if request.method == "POST":
        # Process attendance status submitted per student
        for s in students:
            status_val = request.form.get(f"status_{s.student_id}", "present").lower()
            if status_val not in ("present", "absent", "late", "excused"):
                abort(400, description="Attendance status is invalid.")

            existing_record = AttendanceRecord.query.filter_by(
                student_id=s.student_id,
                att_date=current_date
            ).first()

            if existing_record:
                existing_record.status = status_val
            else:
                new_record = AttendanceRecord(
                    student_id=s.student_id,
                    att_date=current_date,
                    status=status_val
                )
                db.session.add(new_record)

        db.session.commit()
        recalculate_section_risks(section_id)

        log_audit(
            get_current_user().teacher_id,
            "ATTENDANCE_RECORDED",
            f"section_id={section_id}",
            f"Date: {current_date.isoformat()}, Students: {len(students)}"
        )
        flash(f"Attendance for {current_date.isoformat()} saved and risk indicators updated.", "success")
        return redirect(url_for("data_entry.record_attendance", section_id=section_id, date=current_date.isoformat()))

    # Map existing attendance statuses for the selected date
    records = AttendanceRecord.query.filter(
        AttendanceRecord.student_id.in_([s.student_id for s in students]),
        AttendanceRecord.att_date == current_date
    ).all()
    attendance_map = {r.student_id: r.status for r in records}

    return render_template(
        "data_entry/attendance.html",
        section=section,
        students=students,
        selected_date=current_date.isoformat(),
        attendance_map=attendance_map
    )


# ----------------------------------------------------------------------
# 2.3 Record Test Marks
# ----------------------------------------------------------------------

@data_entry_bp.route("/sections/<int:section_id>/marks", methods=["GET", "POST"])
@login_required
def assessments_list(section_id: int):
    """List assessments and form to add a new assessment."""
    section = verify_section_access(section_id)
    form = AssessmentForm()

    if form.validate_on_submit():
        assessment = Assessment(
            section_id=section_id,
            title=sanitize_text(form.title.data),
            assessment_type=sanitize_text(form.assessment_type.data),
            max_marks=float(form.max_marks.data),
            held_on=form.held_on.data
        )
        db.session.add(assessment)
        db.session.commit()

        log_audit(
            get_current_user().teacher_id,
            "ASSESSMENT_CREATED",
            f"assessment_id={assessment.assessment_id}",
            assessment.title
        )
        flash(f"Assessment '{assessment.title}' created. Enter student marks below.", "success")
        return redirect(url_for("data_entry.enter_marks", assessment_id=assessment.assessment_id))

    assessments = (
        Assessment.query.filter_by(section_id=section_id)
        .order_by(Assessment.held_on.desc())
        .all()
    )
    return render_template(
        "data_entry/marks.html",
        section=section,
        assessments=assessments,
        form=form
    )


@data_entry_bp.route("/assessments/<int:assessment_id>/enter", methods=["GET", "POST"])
@login_required
def enter_marks(assessment_id: int):
    """Enter or update marks for all students for a specific assessment."""
    assessment = db.session.get(Assessment, assessment_id)
    if not assessment:
        abort(404)
    section = verify_section_access(assessment.section_id)
    students = Student.query.filter_by(section_id=section.section_id, is_active=True).order_by(Student.roll_no.asc()).all()

    if request.method == "POST":
        for s in students:
            mark_raw = request.form.get(f"marks_{s.student_id}", "").strip()
            if mark_raw != "":
                try:
                    mark_val = float(mark_raw)
                except ValueError:
                    abort(400, description="Marks must be numeric.")
                if not 0 <= mark_val <= assessment.max_marks:
                    abort(400, description="Marks must be between zero and the assessment maximum.")

                record = MarkRecord.query.filter_by(
                    assessment_id=assessment.assessment_id,
                    student_id=s.student_id
                ).first()

                if record:
                    record.marks_obtained = mark_val
                else:
                    record = MarkRecord(
                        assessment_id=assessment.assessment_id,
                        student_id=s.student_id,
                        marks_obtained=mark_val
                    )
                    db.session.add(record)

        db.session.commit()
        recalculate_section_risks(section.section_id)

        log_audit(
            get_current_user().teacher_id,
            "MARKS_RECORDED",
            f"assessment_id={assessment_id}",
            f"Updated marks for {len(students)} students"
        )
        flash(f"Marks for '{assessment.title}' saved successfully.", "success")
        return redirect(url_for("data_entry.assessments_list", section_id=section.section_id))

    existing_records = MarkRecord.query.filter_by(assessment_id=assessment.assessment_id).all()
    marks_map = {r.student_id: r.marks_obtained for r in existing_records}

    return render_template(
        "data_entry/enter_marks.html",
        assessment=assessment,
        section=section,
        students=students,
        marks_map=marks_map
    )


# ----------------------------------------------------------------------
# 2.4 Record Assignment Scores
# ----------------------------------------------------------------------

@data_entry_bp.route("/sections/<int:section_id>/assignments", methods=["GET", "POST"])
@login_required
def assignments_list(section_id: int):
    """List assignments and create a new assignment."""
    section = verify_section_access(section_id)
    form = AssignmentForm()

    if form.validate_on_submit():
        assignment = Assignment(
            section_id=section_id,
            title=sanitize_text(form.title.data),
            max_score=float(form.max_score.data),
            due_date=form.due_date.data
        )
        db.session.add(assignment)
        db.session.commit()

        log_audit(
            get_current_user().teacher_id,
            "ASSIGNMENT_CREATED",
            f"assignment_id={assignment.assignment_id}",
            assignment.title
        )
        flash(f"Assignment '{assignment.title}' created. Enter submission scores below.", "success")
        return redirect(url_for("data_entry.enter_assignments", assignment_id=assignment.assignment_id))

    assignments = (
        Assignment.query.filter_by(section_id=section_id)
        .order_by(Assignment.due_date.desc())
        .all()
    )
    return render_template(
        "data_entry/assignments.html",
        section=section,
        assignments=assignments,
        form=form
    )


@data_entry_bp.route("/assignments/<int:assignment_id>/enter", methods=["GET", "POST"])
@login_required
def enter_assignments(assignment_id: int):
    """Enter or update assignment scores and submission status."""
    assignment = db.session.get(Assignment, assignment_id)
    if not assignment:
        abort(404)
    section = verify_section_access(assignment.section_id)
    students = Student.query.filter_by(section_id=section.section_id, is_active=True).order_by(Student.roll_no.asc()).all()

    if request.method == "POST":
        for s in students:
            status_val = request.form.get(f"status_{s.student_id}", "submitted").lower()
            if status_val not in ("submitted", "late", "missing", "pending"):
                status_val = "submitted"

            score_raw = request.form.get(f"score_{s.student_id}", "").strip()
            try:
                score_val = float(score_raw) if score_raw != "" else 0.0
            except ValueError:
                abort(400, description="Assignment scores must be numeric.")
            if not 0 <= score_val <= assignment.max_score:
                abort(400, description="Assignment scores must be between zero and the maximum.")

            sub = AssignmentSubmission.query.filter_by(
                assignment_id=assignment.assignment_id,
                student_id=s.student_id
            ).first()

            if sub:
                sub.status = status_val
                sub.score_obtained = score_val
            else:
                sub = AssignmentSubmission(
                    assignment_id=assignment.assignment_id,
                    student_id=s.student_id,
                    status=status_val,
                    score_obtained=score_val
                )
                db.session.add(sub)

        db.session.commit()
        recalculate_section_risks(section.section_id)

        log_audit(
            get_current_user().teacher_id,
            "ASSIGNMENT_SUBMISSIONS_RECORDED",
            f"assignment_id={assignment_id}",
            f"Recorded for {len(students)} students"
        )
        flash(f"Submissions for '{assignment.title}' recorded successfully.", "success")
        return redirect(url_for("data_entry.assignments_list", section_id=section.section_id))

    existing_subs = AssignmentSubmission.query.filter_by(assignment_id=assignment.assignment_id).all()
    sub_map = {r.student_id: r for r in existing_subs}

    return render_template(
        "data_entry/enter_assignments.html",
        assignment=assignment,
        section=section,
        students=students,
        sub_map=sub_map
    )


# ----------------------------------------------------------------------
# 2.5 Manage Student Indicators
# ----------------------------------------------------------------------

@data_entry_bp.route("/sections/<int:section_id>/indicators", methods=["GET"])
@login_required
def indicators(section_id: int):
    """View and edit multi-dimensional student indicators for students in a section."""
    section = verify_section_access(section_id)
    students = Student.query.filter_by(section_id=section_id, is_active=True).order_by(Student.roll_no.asc()).all()

    return render_template(
        "data_entry/indicators.html",
        section=section,
        students=students
    )


@data_entry_bp.route(
    "/students/<int:student_id>/indicators/edit",
    methods=["GET", "POST"],
    endpoint="edit_indicators",
)
@login_required
def edit_indicators(student_id: int):
    """Edit a student's indicator fields and recompute section scores."""
    student = db.session.get(Student, student_id)
    if student is None or not student.active:
        abort(404)
    section = verify_section_access(student.section_id)

    form = StudentIndicatorsForm(obj=student)
    if form.validate_on_submit():
        student.lms_inactivity_days = form.lms_inactivity_days.data
        student.forum_responses = form.forum_responses.data
        student.diagnostic_score = form.diagnostic_score.data
        student.foundational_concept_mastery = form.foundational_concept_mastery.data
        student.peer_collaboration_score = form.peer_collaboration_score.data
        student.shared_contribution_pct = form.shared_contribution_pct.data
        recompute_section_risks(section.section_id)

        log_audit(
            get_current_user().teacher_id,
            "INDICATORS_UPDATED",
            f"student_id={student_id}",
            f"Updated student indicators for {student.full_name}",
        )
        flash(
            f"Student indicators for '{student.full_name}' updated successfully.",
            "success",
        )
        return redirect(url_for("data_entry.indicators", section_id=section.section_id))

    return render_template(
        "data_entry/edit_indicators.html",
        form=form,
        section=section,
        student=student,
    )


@data_entry_bp.route("/sections/<int:section_id>/indicators/template.csv")
@login_required
def export_indicators_template(section_id: int):
    """Download CSV template for bulk 6-domain indicator uploads."""
    import csv
    import io
    from flask import Response
    from app.security import sanitize_csv_value

    section = verify_section_access(section_id)
    students = Student.query.filter_by(section_id=section_id, is_active=True).order_by(Student.roll_no.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
    writer.writerow([
        sanitize_csv_value("Roll Number"),
        sanitize_csv_value("Full Name"),
        sanitize_csv_value("Diagnostic Pre-Test (%)"),
        sanitize_csv_value("Foundational Concept Mastery (%)"),
        sanitize_csv_value("LMS Inactivity (Days)"),
        sanitize_csv_value("Forum Responses"),
        sanitize_csv_value("Teamwork Rating (%)"),
        sanitize_csv_value("Shared Contribution (%)"),
    ])

    for s in students:
        writer.writerow([
            sanitize_csv_value(s.roll_no),
            sanitize_csv_value(s.full_name),
            sanitize_csv_value(str(s.diagnostic_score if s.diagnostic_score is not None else 70.0)),
            sanitize_csv_value(str(s.foundational_concept_mastery if s.foundational_concept_mastery is not None else 75.0)),
            sanitize_csv_value(str(s.lms_inactivity_days if s.lms_inactivity_days is not None else 1)),
            sanitize_csv_value(str(s.forum_responses if s.forum_responses is not None else 4)),
            sanitize_csv_value(str(s.peer_collaboration_score if s.peer_collaboration_score is not None else 80.0)),
            sanitize_csv_value(str(s.shared_contribution_pct if s.shared_contribution_pct is not None else 25.0)),
        ])

    filename = f"indicators_template_sec_{section.section_id}.csv"
    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    return response


@data_entry_bp.route("/sections/<int:section_id>/indicators/upload-csv", methods=["POST"])
@login_required
def upload_indicators_csv(section_id: int):
    """Bulk update student indicators via CSV upload."""
    import csv
    import io
    section = verify_section_access(section_id)

    file = request.files.get("csv_file")
    if not file or not file.filename or not file.filename.lower().endswith(".csv"):
        flash("Please upload a valid CSV file.", "warning")
        return redirect(url_for("data_entry.indicators", section_id=section_id))

    text = file.stream.read().decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if header is None or len(header) < 8:
        abort(400, description="The indicator CSV must contain all eight columns.")

    updates = []
    for row_number, row in enumerate(reader, start=2):
        if not row:
            continue
        if len(row) != 8:
            abort(400, description=f"CSV row {row_number} must contain eight columns.")
        student = Student.query.filter_by(
            section_id=section_id, roll_no=row[0].strip()
        ).first()
        if student is None:
            continue
        try:
            values = (
                float(row[2]),
                float(row[3]),
                int(row[4]),
                int(row[5]),
                float(row[6]),
                float(row[7]),
            )
        except ValueError:
            abort(400, description=f"CSV row {row_number} contains invalid numeric data.")
        if not (
            0 <= values[0] <= 100
            and 0 <= values[1] <= 100
            and values[2] >= 0
            and values[3] >= 0
            and 0 <= values[4] <= 100
            and 0 <= values[5] <= 100
        ):
            abort(400, description=f"CSV row {row_number} contains out-of-range values.")
        updates.append((student, values))

    for student, values in updates:
        (
            student.diagnostic_score,
            student.foundational_concept_mastery,
            student.lms_inactivity_days,
            student.forum_responses,
            student.peer_collaboration_score,
            student.shared_contribution_pct,
        ) = values

    db.session.commit()
    recalculate_section_risks(section_id)
    log_audit(
        get_current_user().teacher_id,
        "BULK_INDICATORS_UPLOADED",
        f"section_id={section_id}",
        f"Bulk updated {len(updates)} student indicator profiles via CSV"
    )
    flash(f"Successfully updated student indicators for {len(updates)} students.", "success")

    return redirect(url_for("data_entry.indicators", section_id=section_id))
