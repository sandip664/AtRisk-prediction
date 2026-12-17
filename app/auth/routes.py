from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User
from app.auth.forms import (
    LoginForm,
    PasswordResetRequestForm,
    RegistrationForm,
)


auth_bp = Blueprint("auth", __name__)


def _safe_next_url(target):
    if not target or "\\" in target or any(ord(char) < 32 for char in target):
        return False
    parsed = urlsplit(target)
    return (
        target.startswith("/")
        and not target.startswith("//")
        and not parsed.scheme
        and not parsed.netloc
    )


@auth_bp.route("/", methods=["GET", "POST"])
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = RegistrationForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash("Email address already registered. Please log in.", "danger")
            return redirect(url_for("auth.login"))

        user = User(
            full_name=form.full_name.data,
            email=form.email.data,
            password_hash=generate_password_hash(form.password.data),
        )
        db.session.add(user)
        db.session.commit()
        flash("Account created successfully! You can now log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/registration.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        password = form.password.data
        if (
            user
            and user.active
            and password is not None
            and check_password_hash(user.password_hash, password)
        ):
            session.clear()
            session.permanent = True
            login_user(user, remember=bool(form.remember.data))
            flash("Logged in successfully!", "success")
            next_page = request.args.get("next")
            if next_page is not None and _safe_next_url(next_page):
                return redirect(next_page)
            if user.role == "admin":
                return redirect(url_for("admin.index"))
            return redirect(url_for("dashboard.index"))
        flash("Login failed. Check your email and password.", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = PasswordResetRequestForm()
    notice = None
    if form.validate_on_submit():
        notice = "Password reset email is not configured yet. Please contact your system administrator."
    return render_template(
        "auth/forgot_password.html",
        form=form,
        notice=notice,
    )
