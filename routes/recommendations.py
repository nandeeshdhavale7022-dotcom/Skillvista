from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models import LearningRoadmap, Recommendation, SkillGapAnalysis, db
from services import RecommendationService
from utils.decorators import login_required

recommendations_bp = Blueprint("recommendations", __name__)


@recommendations_bp.route("/career-recommendations")
@login_required
def career_recommendations():
    """Display career role recommendations stored for the authenticated student."""
    student = g.current_student

    recommendations = (
        Recommendation.query.filter_by(student_id=student.id)
        .order_by(Recommendation.priority_rank.asc(), Recommendation.created_at.desc())
        .all()
    )
    if not recommendations:
        RecommendationService.generate_career_recommendations(student.id)
        recommendations = (
            Recommendation.query.filter_by(student_id=student.id)
            .order_by(Recommendation.priority_rank.asc(), Recommendation.created_at.desc())
            .all()
        )

    return render_template(
        "recommendations/career_recommendations.html",
        recommendations=recommendations,
        service_status=RecommendationService.get_status(),
    )


@recommendations_bp.route("/career-recommendations/generate", methods=["POST"])
@login_required
def generate_career_recommendations():
    """Refresh ranked career recommendations for the authenticated student."""
    student = g.current_student
    try:
        generated = RecommendationService.generate_career_recommendations(student.id)
    except (ValueError, PermissionError) as error:
        flash(str(error), "danger")
        return redirect(url_for("recommendations.career_recommendations"))

    if generated:
        flash(f"Career recommendations refreshed ({len(generated)} roles found).", "success")
    else:
        flash("Upload and analyze a parsed resume before generating career recommendations.", "warning")
    return redirect(url_for("recommendations.career_recommendations"))


@recommendations_bp.route("/learning-roadmap")
@login_required
def learning_roadmap():
    """Display personalized learning roadmap milestones for the authenticated student."""
    student = g.current_student

    roadmap_items = (
        LearningRoadmap.query.filter_by(student_id=student.id)
        .order_by(LearningRoadmap.phase_order.asc(), LearningRoadmap.created_at.asc())
        .all()
    )
    if not roadmap_items:
        latest_analysis = (
            SkillGapAnalysis.query.filter_by(student_id=student.id)
            .order_by(SkillGapAnalysis.created_at.desc())
            .first()
        )
        if latest_analysis is not None:
            RecommendationService.generate_learning_roadmap(student.id, latest_analysis.id)
            roadmap_items = (
                LearningRoadmap.query.filter_by(student_id=student.id)
                .order_by(LearningRoadmap.phase_order.asc(), LearningRoadmap.created_at.asc())
                .all()
            )

    return render_template(
        "recommendations/learning_roadmap.html",
        roadmap_items=roadmap_items,
        service_status=RecommendationService.get_status(),
    )


@recommendations_bp.route("/learning-roadmap/generate", methods=["POST"])
@login_required
def generate_learning_roadmap():
    """Refresh learning milestones from the student's latest skill-gap analysis."""
    student = g.current_student
    latest_analysis = (
        SkillGapAnalysis.query.filter_by(student_id=student.id)
        .order_by(SkillGapAnalysis.created_at.desc())
        .first()
    )
    if latest_analysis is None:
        flash("Run a skill gap analysis before generating a learning roadmap.", "warning")
        return redirect(url_for("recommendations.learning_roadmap"))

    generated = RecommendationService.generate_learning_roadmap(
        student.id,
        latest_analysis.id,
    )
    if generated:
        flash(
            f"Learning roadmap refreshed ({len(generated)} milestones found).",
            "success",
        )
    else:
        flash(
            "No missing or partially matched skills were found for a roadmap.",
            "info",
        )
    return redirect(url_for("recommendations.learning_roadmap"))


@recommendations_bp.route(
    "/learning-roadmap/<int:item_id>/status",
    methods=["POST"],
)
@recommendations_bp.route(
    "/learning-roadmap/status/<int:item_id>",
    methods=["POST"],
)
@login_required
def update_learning_roadmap_status(item_id: int):
    """Update a student-owned roadmap milestone status."""
    student = g.current_student
    item = db.session.get(LearningRoadmap, item_id)
    if item is None:
        abort(404)
    if item.student_id != student.id:
        abort(403)

    status = (request.form.get("status") or "").strip().lower()
    allowed_statuses = {"not_started", "in_progress", "completed"}
    if status not in allowed_statuses:
        flash("Please select a valid roadmap milestone status.", "danger")
        return redirect(url_for("recommendations.learning_roadmap"))

    item.completion_status = status
    db.session.commit()
    flash(
        f"'{item.skill_name}' roadmap milestone updated to "
        f"{status.replace('_', ' ')}.",
        "success",
    )
    return redirect(url_for("recommendations.learning_roadmap"))
