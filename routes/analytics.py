import json
from pathlib import Path
from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_wtf.csrf import generate_csrf

from services import DatasetAnalyticsService, EssentialSkillsPcaService
from models import db
from utils.decorators import admin_required, login_required

analytics_bp = Blueprint("analytics", __name__)


def _wants_json_response() -> bool:
    return "application/json" in request.headers.get("Accept", "").lower()


def _action_response(
    success: bool,
    message: str,
    *,
    status_code: int = 200,
    extra: dict | None = None,
):
    if _wants_json_response():
        payload = {"success": success, "message": message}
        if extra:
            payload.update(extra)
        return jsonify(payload), status_code

    flash(message, "success" if success else "danger")
    return redirect(url_for("analytics.intelligent_analytics"))


def _safe_json(raw: str | None, default):
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default


def _build_analytics_context():
    """Assemble current active dataset, column mappings, analysis, and student aggregates."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    essential_skills_pca = None
    essential_skills_error = None
    try:
        essential_skills_pca = EssentialSkillsPcaService.analyze(
            current_app.config["ESSENTIAL_SKILLS_CSV"]
        )
    except FileNotFoundError:
        current_app.logger.exception("Bundled essential-skills dataset is unavailable.")
        essential_skills_error = "The supplementary essential-skills dataset is unavailable."
    except ValueError as exc:
        current_app.logger.warning("Unable to run essential-skills PCA: %s", exc)
        essential_skills_error = "The supplementary essential-skills dataset could not be analyzed."

    columns = []
    mapping_dict = {}
    overview = None
    skill_analytics = None
    role_analytics = None
    data_quality = None
    preview = None

    if active_dataset is not None:
        columns = _safe_json(active_dataset.columns_json, [])
        if active_dataset.column_mapping is not None:
            mapping_dict = active_dataset.column_mapping.to_dict()
        if active_dataset.analysis_record is not None:
            rec = active_dataset.analysis_record
            overview = _safe_json(rec.overview_json, {})
            skill_analytics = _safe_json(rec.skill_analytics_json, {})
            role_analytics = _safe_json(rec.role_analytics_json, {})
            data_quality = _safe_json(rec.data_quality_json, {})
        preview = DatasetAnalyticsService.get_dataset_preview(active_dataset, page=1, per_page=10)

    student_analytics = DatasetAnalyticsService.get_student_skill_gap_analytics()

    return {
        "active_dataset": active_dataset,
        "columns": columns,
        "mapping": mapping_dict,
        "overview": overview,
        "skill_analytics": skill_analytics,
        "role_analytics": role_analytics,
        "data_quality": data_quality,
        "preview": preview,
        "student_analytics": student_analytics,
        "essential_skills_pca": essential_skills_pca,
        "essential_skills_error": essential_skills_error,
    }


@analytics_bp.route("/intelligent-analytics")
@analytics_bp.route("/analytics")
@login_required
def intelligent_analytics():
    """Render the Intelligent Data Analytics workspace."""
    ctx = _build_analytics_context()
    return render_template(
        "analytics/intelligent_analytics.html",
        student=g.current_student,
        **ctx,
    )


@analytics_bp.route("/analytics-app")
@login_required
def analytics_frontend():
    """Serve the built React analytics app or its Vite development entry point."""
    vite_dev_server = current_app.config.get("VITE_DEV_SERVER")
    if vite_dev_server:
        return render_template(
            "analytics/react_app.html",
            vite_dev_server=vite_dev_server,
            bundle_url=None,
            stylesheet_urls=[],
        )

    assets_dir = Path(current_app.static_folder) / "analytics-app"
    manifest_path = assets_dir / ".vite" / "manifest.json"
    if not manifest_path.is_file():
        return (
            "React analytics frontend is not built. Run `npm --prefix frontend run build`.",
            503,
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entry = manifest.get("index.html")
    if not isinstance(entry, dict) or not entry.get("file"):
        raise RuntimeError("React analytics build manifest is missing its index.html entry.")

    bundle_url = url_for(
        "static",
        filename=f"analytics-app/{entry['file']}",
    )
    stylesheet_urls = [
        url_for("static", filename=f"analytics-app/{stylesheet}")
        for stylesheet in entry.get("css", [])
    ]
    return render_template(
        "analytics/react_app.html",
        vite_dev_server=None,
        bundle_url=bundle_url,
        stylesheet_urls=stylesheet_urls,
    )


@analytics_bp.route("/analytics/frontend-config")
@login_required
def analytics_frontend_config():
    """Return frontend capabilities and the session-bound CSRF token."""
    return jsonify(
        {
            "is_admin": bool(g.current_student.is_admin),
            "csrf_token": generate_csrf(),
            "login_url": url_for(
                "auth.login",
                next=url_for("analytics.analytics_frontend"),
            ),
        }
    )


@analytics_bp.route("/analytics/upload-dataset", methods=["POST"])
@admin_required
def upload_dataset():
    """Administrator-only endpoint to upload or replace the active placement CSV dataset."""
    uploaded_file = request.files.get("dataset_file")
    if uploaded_file is None or not uploaded_file.filename:
        if _wants_json_response():
            return jsonify(
                {"success": False, "message": "Please select a CSV dataset file to upload."}
            ), 400
        flash("Please select a CSV dataset file to upload.", "warning")
        return redirect(url_for("analytics.intelligent_analytics"))

    success, dataset_file, message = DatasetAnalyticsService.validate_and_save_csv(
        file_storage=uploaded_file,
        dataset_folder=current_app.config["DATASET_FOLDER"],
        admin_student_id=g.current_student.id,
        max_bytes=current_app.config.get("MAX_DATASET_SIZE_BYTES", 15 * 1024 * 1024),
    )
    dataset_summary = (
        {
            "filename": dataset_file.original_filename,
            "row_count": dataset_file.row_count,
            "column_count": dataset_file.column_count,
        }
        if dataset_file is not None
        else None
    )
    return _action_response(
        success,
        message,
        status_code=200 if success else 400,
        extra={"dataset": dataset_summary} if dataset_summary else None,
    )


@analytics_bp.route("/analytics/column-mapping", methods=["POST"])
@admin_required
def column_mapping():
    """Administrator-only endpoint to save configurable CSV column mappings."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None:
        return _action_response(
            False,
            "Please upload a CSV dataset before configuring column mappings.",
            status_code=400,
        )

    success, message = DatasetAnalyticsService.save_column_mapping(
        dataset_file=active_dataset,
        mapping_payload=request.form.to_dict(),
    )
    return _action_response(success, message, status_code=200 if success else 400)


@analytics_bp.route("/analytics/clean-dataset", methods=["POST"])
@admin_required
def clean_dataset():
    """Administrator-only endpoint to generate a separate cleaned CSV copy for review."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None:
        return _action_response(False, "No active dataset available to clean.", status_code=400)

    result = DatasetAnalyticsService.create_cleaned_copy(active_dataset)
    message = (
        f"Created separate cleaned copy '{result['cleaned_filename']}' "
        f"({result['cleaned_rows']} rows kept, {result['duplicates_removed']} duplicate rows removed). "
        "Original uploaded dataset was not modified."
    )
    return _action_response(True, message, extra=result)


@analytics_bp.route("/analytics/recompute", methods=["POST"])
@admin_required
def recompute_dataset():
    """Recompute persisted analytics from the original CSV and current mapping."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None:
        return _action_response(
            False,
            "No active dataset available to analyze.",
            status_code=400,
        )

    DatasetAnalyticsService.compute_and_store_analysis(active_dataset)
    db.session.commit()
    return _action_response(True, "Dataset analytics recomputed from the original uploaded CSV.")


@analytics_bp.route("/analytics/download/<kind>")
@admin_required
def download_dataset(kind: str):
    """Download the original or cleaned copy of the active placement CSV."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None:
        flash("No active dataset is available for download.", "warning")
        return redirect(url_for("analytics.intelligent_analytics"))

    if kind == "cleaned":
        file_path = active_dataset.cleaned_file_path
        download_name = (
            f"cleaned_{active_dataset.original_filename}"
            if active_dataset.original_filename
            else "cleaned_dataset.csv"
        )
    elif kind == "original":
        file_path = active_dataset.file_path
        download_name = active_dataset.original_filename or "placement_dataset.csv"
    else:
        flash("Invalid dataset download type.", "danger")
        return redirect(url_for("analytics.intelligent_analytics"))

    if not file_path:
        flash("The cleaned dataset copy has not been generated yet.", "warning")
        return redirect(url_for("analytics.intelligent_analytics"))

    resolved_path = Path(file_path).resolve()
    dataset_folder = Path(current_app.config["DATASET_FOLDER"]).resolve()
    if not resolved_path.is_file() or dataset_folder not in resolved_path.parents:
        flash("The requested dataset file is unavailable.", "danger")
        return redirect(url_for("analytics.intelligent_analytics"))

    return send_file(
        resolved_path,
        mimetype="text/csv",
        as_attachment=True,
        download_name=download_name,
    )


@analytics_bp.route("/analytics/dataset-overview")
@login_required
def dataset_overview():
    """Return active dataset overview stats as JSON."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None or active_dataset.analysis_record is None:
        return jsonify({"available": False, "overview": None}), 200

    overview = _safe_json(active_dataset.analysis_record.overview_json, {})
    return (
        jsonify(
            {
                "available": True,
                "filename": active_dataset.original_filename,
                "upload_status": active_dataset.upload_status,
                "columns": _safe_json(active_dataset.columns_json, []),
                "mapping": (
                    active_dataset.column_mapping.to_dict()
                    if active_dataset.column_mapping is not None
                    else {}
                ),
                "cleaned_available": bool(active_dataset.cleaned_file_path),
                "overview": overview,
            }
        ),
        200,
    )


@analytics_bp.route("/analytics/essential-skills-pca")
@login_required
def essential_skills_pca():
    """Return PCA results for the bundled standardized occupation skills dataset."""
    try:
        analysis = EssentialSkillsPcaService.analyze(
            current_app.config["ESSENTIAL_SKILLS_CSV"]
        )
    except FileNotFoundError:
        current_app.logger.exception("Bundled essential-skills dataset is unavailable.")
        return jsonify(
            {
                "available": False,
                "message": "The bundled essential-skills dataset is unavailable.",
            }
        ), 503
    except ValueError as exc:
        current_app.logger.warning("Unable to run essential-skills PCA: %s", exc)
        return jsonify({"available": False, "message": str(exc)}), 422
    return jsonify(analysis), 200


@analytics_bp.route("/analytics/dataset-preview")
@login_required
def dataset_preview():
    """Return paginated preview rows from the active CSV dataset as JSON."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None:
        return jsonify({"available": False, "rows": [], "columns": []}), 200

    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=10, type=int)
    preview = DatasetAnalyticsService.get_dataset_preview(
        active_dataset, page=page, per_page=per_page
    )
    return jsonify({"available": True, **preview}), 200


@analytics_bp.route("/analytics/skill-frequency")
@login_required
def skill_frequency():
    """Return normalized technical and soft skill frequencies as JSON."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None or active_dataset.analysis_record is None:
        return jsonify({"available": False}), 200

    skill_analytics = _safe_json(active_dataset.analysis_record.skill_analytics_json, {})
    return jsonify({"available": True, **skill_analytics}), 200


@analytics_bp.route("/analytics/job-role-analysis")
@login_required
def job_role_analysis():
    """Return job-role distribution, comparison, and skills for an optional selected role."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None or active_dataset.analysis_record is None:
        return jsonify({"available": False}), 200

    selected_role = (request.args.get("role") or "").strip()
    role_analytics = _safe_json(active_dataset.analysis_record.role_analytics_json, {})
    skill_analytics = _safe_json(active_dataset.analysis_record.skill_analytics_json, {})
    skills_by_role = skill_analytics.get("skills_by_role", {})

    if not selected_role and role_analytics.get("role_counts"):
        selected_role = role_analytics["role_counts"][0]["role"]

    selected_role_skills = skills_by_role.get(selected_role, []) if selected_role else []
    return (
        jsonify(
            {
                "available": role_analytics.get("available", False),
                "selected_role": selected_role,
                "selected_role_skills": selected_role_skills,
                **role_analytics,
            }
        ),
        200,
    )


@analytics_bp.route("/analytics/data-quality")
@login_required
def data_quality():
    """Return dataset quality diagnostics and cleaning suggestions as JSON."""
    active_dataset = DatasetAnalyticsService.get_active_dataset()
    if active_dataset is None or active_dataset.analysis_record is None:
        return jsonify({"available": False}), 200

    quality = _safe_json(active_dataset.analysis_record.data_quality_json, {})
    return jsonify({"available": True, **quality}), 200


@analytics_bp.route("/analytics/student-skill-gaps")
@login_required
def student_skill_gaps():
    """Return anonymized aggregate student skill gap analytics as JSON."""
    return jsonify(DatasetAnalyticsService.get_student_skill_gap_analytics()), 200
