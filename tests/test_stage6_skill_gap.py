import io
import json
import pytest

from app import create_app
from models import JobRole, Resume, SkillGapAnalysis, SkillMatchResult, Student, db
from services import MLAnalyzerService, SkillNormalizationService
from tests.test_stage5_resume_analyzer import _build_minimal_pdf_bytes


@pytest.fixture
def app(tmp_path):
    """Create an isolated Flask app with seeded sample roles for Stage 6 testing."""
    db_file = tmp_path / "test_stage6.db"
    application = create_app("testing")
    application.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file.as_posix()}"
    application.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")

    with application.app_context():
        db.create_all()
        from services import JobRoleService

        JobRoleService.seed_sample_roles_if_needed(application.config["DATASET_FOLDER"])
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Provide a Flask test client."""
    return app.test_client()


def _register_and_login(client, email="tanya@college.edu", full_name="Tanya Sen"):
    client.post(
        "/register",
        data={
            "full_name": full_name,
            "email": email,
            "phone": "+91 9876543210",
            "college_name": "Engineering Institute",
            "degree": "B.Tech",
            "department": "CSE",
            "graduation_year": "2027",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    client.post(
        "/login",
        data={"email": email, "password": "Password123"},
        follow_redirects=True,
    )


def _upload_pdf_resume(client, lines: list[str], filename="tanya_cv.pdf"):
    pdf_bytes = _build_minimal_pdf_bytes(lines)
    return client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(pdf_bytes), filename)},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def test_skill_normalization_and_alias_guardrails():
    """Verify alias mapping, deduplication, and PostgreSQL != SQL / Java != JavaScript rules."""
    normalized = SkillNormalizationService.normalize_skill_list(
        ["js", "JavaScript", "ML", "PostgreSQL", "java"]
    )
    keys = [item["normalized_key"] for item in normalized]
    assert keys == ["javascript", "machine learning", "postgresql", "java"]

    # Ensure PostgreSQL and SQL are NOT treated as exact/identical match
    eval_res = MLAnalyzerService.evaluate_skills(
        resume_skills_raw=[{"name": "PostgreSQL", "category": "technical"}],
        role_requirements=[
            {
                "skill_name": "SQL",
                "normalized_name": "sql",
                "skill_category": "technical",
                "requirement_level": "required",
                "weight": 1.0,
            }
        ],
    )
    assert eval_res["matched_count"] == 0
    assert eval_res["partial_count"] == 1
    assert eval_res["partially_matched_skills"][0]["matched_resume_skill"] == "PostgreSQL"
    assert "TF-IDF cosine similarity" in eval_res["partially_matched_skills"][0]["reason"]

    # Ensure Java does NOT falsely match JavaScript
    java_eval = MLAnalyzerService.evaluate_skills(
        resume_skills_raw=[{"name": "Java", "category": "technical"}],
        role_requirements=[
            {
                "skill_name": "JavaScript",
                "normalized_name": "javascript",
                "skill_category": "technical",
                "requirement_level": "required",
                "weight": 1.0,
            }
        ],
    )
    assert java_eval["matched_count"] == 0
    assert java_eval["partial_count"] == 0
    assert java_eval["missing_count"] == 1


def test_analyze_all_six_roles_and_verify_formulas(app, client):
    """Select each of the 6 seeded roles, analyze resume, verify formulas & dashboard."""
    _register_and_login(client)
    _upload_pdf_resume(
        client,
        [
            "Tanya Sen",
            "tanya@college.edu | +91 9876543210",
            "Education",
            "B.Tech Computer Science, NIT, 2027",
            "Technical Skills",
            "Python, Flask, PostgreSQL, HTML5, CSS3, JavaScript, Git, Pandas, NumPy, Scikit-learn, Communication, Problem Solving",
            "Projects",
            "Built a web application using Flask and PostgreSQL.",
        ],
    )

    with app.app_context():
        resume = Resume.query.first()
        roles = JobRole.query.order_by(JobRole.id.asc()).all()
        assert len(roles) == 6
        resume_id = resume.id
        role_ids = [(r.id, r.title) for r in roles]

    for role_id, role_title in role_ids:
        res = client.post(
            "/analyze-skills",
            data={"resume_id": str(resume_id), "job_role_id": str(role_id)},
            follow_redirects=True,
        )
        assert res.status_code == 200
        html = res.data.decode("utf-8")
        assert f"Skill Gap Report: {role_title}" in html

    with app.app_context():
        analyses = SkillGapAnalysis.query.all()
        assert len(analyses) == 6
        for analysis in analyses:
            total = analysis.total_required_count
            assert total > 0
            expected_gap = round((analysis.missing_count / total) * 100.0, 1)
            expected_ready = round(
                ((analysis.matched_count + 0.5 * analysis.partial_count) / total) * 100.0,
                1,
            )
            assert analysis.skill_gap_percentage == expected_gap
            assert analysis.readiness_score == expected_ready
            assert SkillMatchResult.query.filter_by(analysis_id=analysis.id).count() >= total

    # History & Dashboard reflect real database analysis
    hist_html = client.get("/skill-gap-history").data.decode("utf-8")
    assert "Machine Learning Engineer" in hist_html

    dash_html = client.get("/dashboard").data.decode("utf-8")
    assert "Latest Analyzed Role:" in dash_html
    assert "partially matched" in dash_html


def test_empty_resume_skills_and_unconfigured_role_no_divide_by_zero(app, client):
    """Handle resumes with zero extracted skills and job roles with zero requirements."""
    _register_and_login(client)
    _upload_pdf_resume(
        client,
        [
            "Plain Candidate",
            "plain@college.edu | +91 9000011111",
            "Education",
            "Bachelor of Engineering 2027",
            "Summary",
            "Motivated graduate looking for an engineering internship opportunity.",
        ],
        filename="no_skills_cv.pdf",
    )

    with app.app_context():
        resume_id = Resume.query.first().id
        python_role = JobRole.query.filter_by(title="Python Developer").first()
        empty_role = JobRole(title="Unconfigured Role", category="Custom")
        db.session.add(empty_role)
        db.session.commit()
        python_role_id = python_role.id
        empty_role_id = empty_role.id

    # Resume with 0 extracted skills -> 100% gap, 0% readiness
    res_zero_skills = client.post(
        "/analyze-skills",
        data={"resume_id": str(resume_id), "job_role_id": str(python_role_id)},
        follow_redirects=True,
    )
    assert res_zero_skills.status_code == 200
    assert b"100.0%" in res_zero_skills.data

    # Role with 0 requirements -> no ZeroDivisionError
    res_empty_role = client.post(
        "/analyze-skills",
        data={"resume_id": str(resume_id), "job_role_id": str(empty_role_id)},
        follow_redirects=True,
    )
    assert res_empty_role.status_code == 200
    assert b"No Configured Role Requirements" in res_empty_role.data


def test_student_cannot_access_another_students_skill_gap_results(app, client):
    """Verify strict 403 ownership isolation on /skill-gap-results and /analyze-skills."""
    _register_and_login(client, email="user1@college.edu", full_name="User One")
    _upload_pdf_resume(
        client,
        [
            "User One",
            "user1@college.edu | 9876543210",
            "Skills",
            "Python, Flask, SQL, Git, Communication",
        ],
    )

    with app.app_context():
        resume_id = Resume.query.first().id
        role_id = JobRole.query.first().id

    client.post(
        "/analyze-skills",
        data={"resume_id": str(resume_id), "job_role_id": str(role_id)},
        follow_redirects=True,
    )
    with app.app_context():
        analysis_id = SkillGapAnalysis.query.first().id

    client.post("/logout", follow_redirects=True)
    _register_and_login(client, email="user2@college.edu", full_name="User Two")

    assert client.get(f"/skill-gap-results/{analysis_id}").status_code == 403
    assert (
        client.post(
            "/analyze-skills",
            data={"resume_id": str(resume_id), "job_role_id": str(role_id)},
        ).status_code
        == 403
    )
