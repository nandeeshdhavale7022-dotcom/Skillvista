import json
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from models import (
    AnalysisResult,
    JobRole,
    LearningRoadmap,
    Recommendation,
    Resume,
    SkillGapAnalysis,
    db,
)
from services import (
    JobRoleService,
    MLAnalyzerService,
    NLPSkillService,
    ResumeAnalyzerService,
    ResumeParserService,
)
from utils.decorators import login_required
from utils.file_helpers import (
    delete_stored_file,
    save_uploaded_resume,
    validate_resume_file_content,
)

analyzer_bp = Blueprint("analyzer", __name__)


def _safe_json(raw_value: str | None, default):
    """Safely deserialize JSON text from database columns."""
    if not raw_value:
        return default
    try:
        return json.loads(raw_value)
    except (ValueError, TypeError):
        return default


def _handle_resume_upload():
    """Validate, store, parse, and analyze a student's uploaded PDF/DOCX resume."""
    student = g.current_student
    uploaded_file = request.files.get("resume_file")
    if uploaded_file is None or not uploaded_file.filename:
        flash("Please select a PDF or DOCX resume file to upload.", "warning")
        return redirect(url_for("analyzer.resume_analyzer"))

    is_valid, _, err_msg = validate_resume_file_content(
        file_storage=uploaded_file,
        allowed_extensions=current_app.config["ALLOWED_RESUME_EXTENSIONS"],
        max_bytes=current_app.config.get("MAX_RESUME_SIZE_BYTES", 5 * 1024 * 1024),
    )
    if not is_valid:
        flash(err_msg, "danger")
        return redirect(url_for("analyzer.resume_analyzer"))

    file_meta = save_uploaded_resume(
        file_storage=uploaded_file,
        upload_folder=current_app.config["UPLOAD_FOLDER"],
        student_id=student.id,
    )
    resume = ResumeAnalyzerService.analyze_and_save_resume(student, file_meta)

    if resume.parse_status == "unreadable":
        flash(
            resume.parse_error
            or "Text extraction was unsuccessful. The resume appears empty or scanned.",
            "warning",
        )
        return redirect(url_for("analyzer.resume_results", resume_id=resume.id))

    flash(
        f"Resume '{resume.original_filename}' analyzed successfully!",
        "success",
    )
    return redirect(url_for("analyzer.resume_results", resume_id=resume.id))


@analyzer_bp.route("/resume-analyzer", methods=["GET", "POST"])
@login_required
def resume_analyzer():
    """Render the Resume Analyzer upload workspace or process direct uploads."""
    if request.method == "POST":
        return _handle_resume_upload()

    student = g.current_student
    resumes = (
        Resume.query.filter_by(student_id=student.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )
    latest_parsed = next((r for r in resumes if r.parse_status == "parsed"), None)

    return render_template(
        "analyzer/resume_analyzer.html",
        resumes=resumes[:5],
        total_resumes=len(resumes),
        latest_parsed=latest_parsed,
        parser_status=ResumeParserService.get_status(),
    )


@analyzer_bp.route("/upload-resume", methods=["POST"])
@login_required
def upload_resume():
    """Dedicated POST endpoint to upload and analyze a resume."""
    return _handle_resume_upload()


@analyzer_bp.route("/resume-results/<int:resume_id>")
@login_required
def resume_results(resume_id: int):
    """Display the detailed Resume Analysis Report for a student-owned resume."""
    student = g.current_student
    resume = db.session.get(Resume, resume_id)
    if resume is None:
        abort(404)
    if resume.student_id != student.id:
        abort(403)

    extracted_info = _safe_json(resume.extracted_info_json, {})
    quality_report = _safe_json(resume.analysis_results_json, {})
    missing_sections = _safe_json(resume.missing_sections_json, [])

    return render_template(
        "analyzer/resume_results.html",
        resume=resume,
        extracted_info=extracted_info,
        quality_report=quality_report,
        missing_sections=missing_sections,
    )


@analyzer_bp.route("/resume-history")
@login_required
def resume_history():
    """List all uploaded resumes and analysis summaries for the logged-in student."""
    student = g.current_student
    resumes = (
        Resume.query.filter_by(student_id=student.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )
    enriched = []
    for item in resumes:
        skills = _safe_json(item.parsed_skills_json, [])
        enriched.append(
            {
                "resume": item,
                "skill_count": len(skills) if isinstance(skills, list) else 0,
            }
        )

    return render_template(
        "analyzer/resume_history.html",
        resume_entries=enriched,
    )


@analyzer_bp.route("/delete-resume/<int:resume_id>", methods=["POST"])
@login_required
def delete_resume(resume_id: int):
    """Delete a student-owned resume file and its associated analysis records."""
    student = g.current_student
    resume = db.session.get(Resume, resume_id)
    if resume is None:
        abort(404)
    if resume.student_id != student.id:
        abort(403)

    filename = resume.original_filename
    has_remaining_resumes = (
        Resume.query.filter(
            Resume.student_id == student.id,
            Resume.id != resume.id,
        ).first()
        is not None
    )
    analysis_results = AnalysisResult.query.filter_by(
        student_id=student.id, resume_id=resume.id
    ).all()
    analysis_result_ids = [analysis.id for analysis in analysis_results]
    if analysis_result_ids:
        Recommendation.query.filter(
            Recommendation.student_id == student.id,
            Recommendation.analysis_result_id.in_(analysis_result_ids),
        ).delete(synchronize_session=False)
        LearningRoadmap.query.filter(
            LearningRoadmap.student_id == student.id,
            LearningRoadmap.analysis_result_id.in_(analysis_result_ids),
        ).delete(synchronize_session=False)

    for analysis in SkillGapAnalysis.query.filter_by(
        student_id=student.id, resume_id=resume.id
    ).all():
        db.session.delete(analysis)
    for analysis in analysis_results:
        db.session.delete(analysis)

    delete_stored_file(resume.file_path)
    db.session.delete(resume)
    if not has_remaining_resumes:
        Recommendation.query.filter_by(student_id=student.id).delete(
            synchronize_session=False
        )
        LearningRoadmap.query.filter_by(student_id=student.id).delete(
            synchronize_session=False
        )
    db.session.commit()

    flash(f"Resume '{filename}' and its analysis record were deleted.", "info")
    next_target = request.form.get("next_page", "history")
    if next_target == "analyzer":
        return redirect(url_for("analyzer.resume_analyzer"))
    return redirect(url_for("analyzer.resume_history"))


@analyzer_bp.route("/skill-gap-analysis")
@analyzer_bp.route("/skill-gap")
@login_required
def skill_gap():
    """Render the Skill Gap Analysis job role & resume selection workspace."""
    student = g.current_student
    selected_role = (request.args.get("role") or student.target_role or "").strip()

    role_summaries = JobRoleService.get_all_roles_summary()
    matched_role = next(
        (
            summary["role"].title
            for summary in role_summaries
            if selected_role and summary["role"].title.casefold() == selected_role.casefold()
        ),
        "",
    )
    unmatched_target_role = selected_role if (selected_role and not matched_role) else ""

    parsed_resumes = (
        Resume.query.filter_by(student_id=student.id, parse_status="parsed")
        .order_by(Resume.uploaded_at.desc())
        .all()
    )
    recent_analyses = (
        SkillGapAnalysis.query.filter_by(student_id=student.id)
        .order_by(SkillGapAnalysis.created_at.desc())
        .limit(5)
        .all()
    )

    return render_template(
        "analyzer/skill_gap.html",
        role_summaries=role_summaries,
        parsed_resumes=parsed_resumes,
        recent_analyses=recent_analyses,
        selected_role=matched_role or selected_role,
        matched_role=matched_role,
        unmatched_target_role=unmatched_target_role,
        nlp_status=NLPSkillService.get_status(),
        ml_status=MLAnalyzerService.get_status(),
    )


@analyzer_bp.route("/analyze-skills", methods=["POST"])
@login_required
def analyze_skills():
    """Compare a student-owned parsed resume against a selected JobRole."""
    student = g.current_student
    resume_id_raw = (request.form.get("resume_id") or "").strip()
    job_role_id_raw = (request.form.get("job_role_id") or "").strip()
    job_role_title = (request.form.get("job_role_title") or "").strip()

    if not resume_id_raw.isdigit():
        flash("Please select an analyzed resume before running Skill Gap Analysis.", "warning")
        return redirect(url_for("analyzer.skill_gap"))

    resume = db.session.get(Resume, int(resume_id_raw))
    if resume is None:
        flash("Selected resume was not found.", "danger")
        return redirect(url_for("analyzer.skill_gap"))
    if resume.student_id != student.id:
        abort(403)
    if resume.parse_status != "parsed":
        flash(
            "This resume has no readable extracted text. Please select or upload a readable PDF/DOCX resume.",
            "warning",
        )
        return redirect(url_for("analyzer.skill_gap"))

    job_role = None
    if job_role_id_raw.isdigit():
        job_role = db.session.get(JobRole, int(job_role_id_raw))
    elif job_role_title:
        job_role = JobRole.query.filter_by(title=job_role_title).first()

    if job_role is None:
        flash("Please select a valid target job role.", "warning")
        return redirect(url_for("analyzer.skill_gap"))

    analysis = MLAnalyzerService.analyze_skill_gap(student.id, resume.id, job_role.id)

    if analysis.status == "no_requirements":
        flash(
            f"'{job_role.title}' currently has no configured skill requirements.",
            "warning",
        )
    else:
        flash(
            f"Skill gap analysis for '{job_role.title}' completed successfully!",
            "success",
        )

    return redirect(url_for("analyzer.skill_gap_results", analysis_id=analysis.id))


@analyzer_bp.route("/skill-gap-results/<int:analysis_id>")
@login_required
def skill_gap_results(analysis_id: int):
    """Display the detailed Skill Gap Analysis report for a student-owned record."""
    student = g.current_student
    analysis = db.session.get(SkillGapAnalysis, analysis_id)
    if analysis is None:
        abort(404)
    if analysis.student_id != student.id:
        abort(403)

    matched_skills = _safe_json(analysis.matched_skills_json, [])
    partial_skills = _safe_json(analysis.partially_matched_skills_json, [])
    missing_skills = _safe_json(analysis.missing_skills_json, [])
    preferred_matches = _safe_json(analysis.preferred_matches_json, [])
    soft_comparison = _safe_json(analysis.soft_skill_comparison_json, [])
    suggested_skills = _safe_json(analysis.suggested_skills_json, [])

    return render_template(
        "analyzer/skill_gap_results.html",
        analysis=analysis,
        matched_skills=matched_skills,
        partial_skills=partial_skills,
        missing_skills=missing_skills,
        preferred_matches=preferred_matches,
        soft_comparison=soft_comparison,
        suggested_skills=suggested_skills,
        semantic_threshold=MLAnalyzerService.SEMANTIC_THRESHOLD,
    )


@analyzer_bp.route("/skill-gap-history")
@login_required
def skill_gap_history():
    """List all skill gap analyses executed by the logged-in student."""
    student = g.current_student
    analyses = (
        SkillGapAnalysis.query.filter_by(student_id=student.id)
        .order_by(SkillGapAnalysis.created_at.desc())
        .all()
    )
    return render_template(
        "analyzer/skill_gap_history.html",
        analyses=analyses,
    )
