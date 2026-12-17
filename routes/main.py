from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from models import ContactMessage, db
from services import DashboardService
from utils.validators import validate_email

main_bp = Blueprint("main", __name__)


def _is_json_request() -> bool:
    """Detect AJAX/fetch requests expecting a JSON response."""
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in (request.headers.get("Accept") or "")
    )


@main_bp.route("/")
def home():
    """Render the SkillVista public home page."""
    supported_roles = DashboardService.get_supported_job_roles()
    return render_template(
        "home.html",
        contact_form={},
        total_supported_roles=len(supported_roles),
    )


@main_bp.route("/contact", methods=["POST"])
def contact():
    """Validate and persist home page contact form submissions."""
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    subject = (request.form.get("subject") or "").strip()
    message_text = (request.form.get("message") or "").strip()

    contact_form = {
        "full_name": full_name,
        "email": email,
        "subject": subject,
        "message": message_text,
    }

    error_message = ""
    if len(full_name) < 2:
        error_message = "Please enter your full name (at least 2 characters)."
    else:
        is_valid_email, email_err = validate_email(email)
        if not is_valid_email:
            error_message = email_err
        elif len(subject) < 3:
            error_message = "Please enter a subject (at least 3 characters)."
        elif len(message_text) < 10:
            error_message = "Please enter a message of at least 10 characters."

    if error_message:
        if _is_json_request():
            return jsonify({"success": False, "message": error_message}), 400
        flash(error_message, "danger")
        return render_template("home.html", contact_form=contact_form), 400

    inquiry = ContactMessage(
        full_name=full_name,
        email=email,
        subject=subject,
        message=message_text,
    )
    db.session.add(inquiry)
    db.session.commit()

    success_msg = "Thank you for reaching out! Your message has been received."
    if _is_json_request():
        return jsonify({"success": True, "message": success_msg}), 201

    flash(success_msg, "success")
    return redirect(url_for("main.home", _anchor="contact"))
