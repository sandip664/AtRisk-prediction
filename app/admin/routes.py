from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import AuditLog, Section, User
from app.admin.forms import SectionForm, TeacherForm
from app.security import admin_required, log_audit, get_current_user


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@login_required
@admin_required
def index():
    recent_logs = (
        AuditLog.query
        .outerjoin(User, AuditLog.user_id == User.id)
        .order_by(AuditLog.timestamp.desc())
        .limit(5)
        .all()
    )
    teachers = (
        User.query
        .filter_by(role="teacher", active=True)
        .order_by(User.full_name)
        .all()
    )
    sections = Section.query.filter_by(active=True).order_by(Section.section_name).all()
    return render_template(
        "admin/index.html",
        total_teachers=User.query.filter_by(role="teacher").count(),
        total_sections=Section.query.count(),
        recent_logs=recent_logs,
        teachers=teachers,
        sections=sections,
    )


@admin_bp.route("/users", methods=["GET", "POST"])
@login_required
@admin_required
def users():
    form = TeacherForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash("Email address already registered.", "danger")
        else:
            db.session.add(
                User(
                    full_name=form.full_name.data,
                    email=form.email.data,
                    password_hash=generate_password_hash(form.password.data),
                    role=form.role.data,
                )
            )
            db.session.commit()
            flash("Teacher account created.", "success")
            return redirect(url_for("admin.users"))

    return render_template(
        "admin/users.html",
        teachers=User.query.order_by(User.full_name).all(),
        form=form,
    )


@admin_bp.route("/users/<int:teacher_id>/toggle", methods=["POST"])
@login_required
@admin_required
def toggle_user_status(teacher_id):
    user = db.session.get(User, teacher_id)
    if user:
        user.is_active = not user.is_active
        db.session.commit()
        flash("User status updated.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/sections", methods=["GET", "POST"])
@login_required
@admin_required
def sections():
    form = SectionForm()
    teachers = User.query.filter_by(role="teacher", active=True).order_by(User.full_name).all()
    form.teacher_id.choices = [(teacher.id, teacher.full_name) for teacher in teachers]
    if form.validate_on_submit():
        db.session.add(
            Section(
                section_name=form.section_name.data,
                subject_name=form.subject_name.data,
                academic_year=form.academic_year.data,
                teacher_id=form.teacher_id.data,
            )
        )
        db.session.commit()
        flash("Section created.", "success")
        return redirect(url_for("admin.sections"))

    return render_template(
        "admin/sections.html",
        sections=Section.query.order_by(Section.section_name).all(),
        form=form,
    )


@admin_bp.route("/audit-logs")
@login_required
@admin_required
def audit_logs():
    page = request.args.get("page", 1, type=int)
    logs = (
        AuditLog.query
        .outerjoin(User, AuditLog.user_id == User.id)
        .order_by(AuditLog.timestamp.desc())
        .paginate(
        page=page,
        per_page=20,
        error_out=False,
        )
    )
    return render_template("admin/audit_logs.html", logs=logs)


@admin_bp.route("/assign-teacher", methods=["POST"])
@login_required
@admin_required
def assign_teacher():
    section_id = request.form.get("section_id", type=int)
    teacher_id = request.form.get("teacher_id", type=int)
    section = db.session.get(Section, section_id) if section_id else None

    if section is None:
        flash("Section not found.", "danger")
        return redirect(url_for("admin.index"))

    if teacher_id:
        teacher = db.session.get(User, teacher_id)
        if teacher is None or teacher.role != "teacher" or not teacher.active:
            flash("A valid active teacher must be selected.", "danger")
            return redirect(url_for("admin.index"))
        section.teacher_id = teacher.id
        action = "TEACHER_ASSIGNED"
        details = f"Section '{section.section_name}' assigned to {teacher.full_name}."
    else:
        section.teacher_id = None
        action = "TEACHER_UNASSIGNED"
        details = f"Teacher unassigned from section '{section.section_name}'."

    db.session.commit()
    log_audit(
        get_current_user().teacher_id,
        action,
        f"section_id={section.section_id}",
        details,
    )
    flash(
        "Teacher unassigned successfully." if teacher_id is None
        else "Teacher assigned successfully.",
        "success",
    )
    return redirect(url_for("admin.index"))
