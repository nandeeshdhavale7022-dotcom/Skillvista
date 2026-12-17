from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from services import (
    DashboardService,
    MLAnalyzerService,
    NLPSkillService,
    RecommendationService,
    ResumeParserService,
)
from utils.decorators import login_required

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the SkillVista student dashboard from authenticated student SQLite records."""
    student = g.current_student
    dashboard_data = DashboardService.get_student_dashboard_data(student)

    pipeline_statuses = {
        "resume_parser": ResumeParserService.get_status(),
        "nlp_skills": NLPSkillService.get_status(),
        "ml_analyzer": MLAnalyzerService.get_status(),
        "recommendations": RecommendationService.get_status(),
    }

    return render_template(
        "dashboard/index.html",
        student=student,
        dashboard=dashboard_data,
        pipeline_statuses=pipeline_statuses,
    )


@dashboard_bp.route("/dashboard/select-role", methods=["POST"])
@login_required
def select_role():
    """Save the student's selected target job role and open Skill Gap Analysis."""
    student = g.current_student
    selected_role = request.form.get("job_role", "")

    if not DashboardService.set_target_role(student, selected_role):
        flash("Please choose a valid supported job role.", "warning")
        return redirect(url_for("dashboard.index"))

    flash(f"Target role updated to '{student.target_role}'.", "success")
    return redirect(url_for("analyzer.skill_gap", role=student.target_role))


@dashboard_bp.route("/api/dashboard/charts")
@login_required
def charts_api():
    """Return authenticated student's real Chart.js analytics payload as JSON."""
    student = g.current_student
    payload = DashboardService.get_chart_payload(student)
    return jsonify(payload), 200
