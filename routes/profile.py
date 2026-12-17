from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from services import AuthService, DashboardService
from utils.decorators import login_required

profile_bp = Blueprint("profile", __name__)


def _student_form_data(student) -> dict[str, str]:
    """Build profile form defaults from the authenticated student record."""
    return {
        "full_name": student.full_name or "",
        "phone": student.phone or "",
        "college_name": student.college_name or "",
        "degree": student.degree or "",
        "department": student.department or "",
        "graduation_year": str(student.graduation_year) if student.graduation_year is not None else "",
        "cgpa": str(student.cgpa) if student.cgpa is not None else "",
        "target_role": student.target_role or "",
    }


@profile_bp.route("/profile", methods=["GET", "POST"])
@login_required
def view_profile():
    """View and update the student's academic and career profile."""
    student = g.current_student
    supported_roles = DashboardService.get_supported_job_roles()

    if request.method == "POST":
        form_data = {
            "full_name": request.form.get("full_name", ""),
            "phone": request.form.get("phone", ""),
            "college_name": request.form.get("college_name", ""),
            "degree": request.form.get("degree", ""),
            "department": request.form.get("department") or request.form.get("branch", ""),
            "graduation_year": request.form.get("graduation_year", ""),
            "cgpa": request.form.get("cgpa", ""),
            "target_role": request.form.get("target_role", ""),
        }
        success, message = AuthService.update_profile(
            student=student,
            full_name=form_data["full_name"],
            phone=form_data["phone"],
            college_name=form_data["college_name"],
            degree=form_data["degree"],
            department=form_data["department"],
            graduation_year_raw=form_data["graduation_year"],
            cgpa_raw=form_data["cgpa"],
            target_role=form_data["target_role"],
        )
        if success:
            session["student_name"] = student.full_name
            flash(message, "success")
            return redirect(url_for("profile.view_profile"))

        flash(message, "danger")
        return (
            render_template(
                "profile/profile.html",
                student=student,
                form_data=form_data,
                supported_roles=supported_roles,
            ),
            400,
        )

    return render_template(
        "profile/profile.html",
        student=student,
        form_data=_student_form_data(student),
        supported_roles=supported_roles,
    )


@profile_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    """Manage account preferences and password updates."""
    student = g.current_student

    if request.method == "POST":
        email_notifications = request.form.get("email_notifications") == "on"
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_new_password = request.form.get("confirm_new_password", "")

        success, message = AuthService.update_settings(
            student=student,
            email_notifications=email_notifications,
            current_password=current_password,
            new_password=new_password,
            confirm_new_password=confirm_new_password,
        )
        if success:
            flash(message, "success")
            return redirect(url_for("profile.settings"))

        flash(message, "danger")
        return render_template("profile/settings.html", student=student), 400

    return render_template("profile/settings.html", student=student)
