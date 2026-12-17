from urllib.parse import urlparse
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from services import AuthService
from utils.decorators import guest_only
from utils.validators import validate_email

auth_bp = Blueprint("auth", __name__)


def _get_safe_next_url(next_target: str | None) -> str | None:
    """Allow redirects only to safe local application paths."""
    if not next_target:
        return None
    parsed = urlparse(next_target)
    if parsed.scheme or parsed.netloc:
        return None
    if not next_target.startswith("/") or next_target.startswith("//"):
        return None
    return next_target


@auth_bp.route("/login", methods=["GET", "POST"])
@guest_only
def login():
    """Handle student login with Remember Me and safe redirect support."""
    next_url = _get_safe_next_url(request.args.get("next") or request.form.get("next"))

    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        remember_me = request.form.get("remember_me") in {"on", "true", "1", "yes"}

        success, student, message = AuthService.authenticate_student(email, password)
        if not success or student is None:
            flash(message, "danger")
            return (
                render_template(
                    "auth/login.html",
                    form_email=email,
                    remember_me=remember_me,
                    next_url=next_url or "",
                ),
                401,
            )

        session.clear()
        session["student_id"] = student.id
        session["student_name"] = student.full_name
        session.permanent = remember_me

        flash(f"Welcome back, {student.full_name}!", "success")
        return redirect(next_url or url_for("dashboard.index"))

    return render_template(
        "auth/login.html",
        form_email="",
        remember_me=False,
        next_url=next_url or "",
    )


@auth_bp.route("/register", methods=["GET", "POST"])
@guest_only
def register():
    """Handle new student account registration."""
    if request.method == "POST":
        form_data = {
            "full_name": request.form.get("full_name", ""),
            "email": request.form.get("email", ""),
            "phone": request.form.get("phone", ""),
            "college_name": request.form.get("college_name", ""),
            "degree": request.form.get("degree", ""),
            "department": request.form.get("department") or request.form.get("branch", ""),
            "graduation_year": request.form.get("graduation_year", ""),
        }
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        success, student, message = AuthService.register_student(
            full_name=form_data["full_name"],
            email=form_data["email"],
            phone=form_data["phone"],
            college_name=form_data["college_name"],
            degree=form_data["degree"],
            department=form_data["department"],
            graduation_year_raw=form_data["graduation_year"],
            password=password,
            confirm_password=confirm_password,
            admin_emails=current_app.config.get("ADMIN_EMAILS", set()),
        )

        if not success:
            flash(message, "danger")
            return render_template("auth/register.html", form_data=form_data), 400

        flash(message, "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form_data={})


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@guest_only
def forgot_password():
    """Password recovery workflow with honest email integration status."""
    mail_configured = AuthService.is_email_service_configured(current_app.config)

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        is_valid_email, email_err = validate_email(email)
        if not is_valid_email:
            flash(email_err, "danger")
            return (
                render_template(
                    "auth/forgot_password.html",
                    form_email=email,
                    mail_configured=mail_configured,
                    recovery_attempted=False,
                ),
                400,
            )

        if not mail_configured:
            flash(
                "No outbound email service (SMTP) is configured on this server, so a reset email could not be sent.",
                "warning",
            )
            return render_template(
                "auth/forgot_password.html",
                form_email=email,
                mail_configured=False,
                recovery_attempted=True,
            )

        flash(
            "Password reset instructions are ready once an email transport handler is hooked into your SMTP provider.",
            "info",
        )
        return render_template(
            "auth/forgot_password.html",
            form_email=email,
            mail_configured=True,
            recovery_attempted=True,
        )

    return render_template(
        "auth/forgot_password.html",
        form_email="",
        mail_configured=mail_configured,
        recovery_attempted=False,
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clear the authenticated session and redirect to home."""
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("main.home"))
