from flask import Blueprint, flash, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models import AuditLog, Section, User
from app.admin.forms import SectionForm, TeacherForm
from app.security import admin_required


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_required
def index():
    recent_logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(5).all()
    security_status = {
        "debug_mode": False,
        "secret_key_length": len(__import__("flask").current_app.config["SECRET_KEY"]),
        "session_cookie_httponly": True,
        "session_cookie_samesite": "Lax",
    }
    return render_template(
        "admin/index.html",
        total_teachers=User.query.count(),
        total_sections=Section.query.count(),
        recent_logs=recent_logs,
        security_status=security_status,
    )


@admin_bp.route("/users", methods=["GET", "POST"])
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
@admin_required
def toggle_user_status(teacher_id):
    user = db.session.get(User, teacher_id)
    if user:
        user.is_active = not user.is_active
        db.session.commit()
        flash("User status updated.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/sections", methods=["GET", "POST"])
@admin_required
def sections():
    form = SectionForm()
    teachers = User.query.order_by(User.full_name).all()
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
@admin_required
def audit_logs():
    page = request.args.get("page", 1, type=int)
    logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).paginate(
        page=page,
        per_page=20,
        error_out=False,
    )
    return render_template("admin/audit_logs.html", logs=logs)
