from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from models import ContactMessage, db
from services import DashboardService, JobRoleService
from utils.validators import validate_email

main_bp = Blueprint("main", __name__)


def _is_json_request() -> bool:
    """Detect AJAX/fetch requests expecting a JSON response."""
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in (request.headers.get("Accept") or "")
    )


def _build_hero_role_previews() -> list[dict]:
    """Return real JobRole skill previews from the catalog for the landing page."""
    summaries = JobRoleService.get_all_roles_summary()
    preferred_order = [
        "Software Developer",
        "Data Analyst",
        "Python Developer",
        "Web Developer",
    ]
    by_title = {item["role"].title: item for item in summaries}
    ordered = [by_title[title] for title in preferred_order if title in by_title]
    for item in summaries:
        if item not in ordered:
            ordered.append(item)
        if len(ordered) >= 4:
            break

    previews: list[dict] = []
    for item in ordered[:4]:
        role = item["role"]
        required = (item["required_technical"] + item["required_soft"])[:6]
        previews.append(
            {
                "title": role.title,
                "category": role.category or "Role",
                "required_skills": required,
                "preferred_skills": item["preferred_technical"][:3],
            }
        )

    if not previews:
        for fallback in DashboardService.get_supported_job_roles()[:4]:
            skills = [
                part.strip().rstrip(".")
                for part in fallback.get("summary", "").split(",")
                if part.strip()
            ][:5]
            previews.append(
                {
                    "title": fallback["title"],
                    "category": fallback.get("category", "Role"),
                    "required_skills": skills,
                    "preferred_skills": [],
                }
            )
    return previews


@main_bp.route("/")
def home():
    """Render the SkillVista public home page."""
    supported_roles = DashboardService.get_supported_job_roles()
    return render_template(
        "home.html",
        contact_form={},
        total_supported_roles=len(supported_roles),
        hero_role_previews=_build_hero_role_previews(),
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
