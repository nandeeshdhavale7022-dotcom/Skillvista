import io
import pytest

from app import create_app
from models import JobRole, Resume, SkillGapAnalysis, db
from services import JobRoleService, RecommendationService
from tests.test_stage5_resume_analyzer import _build_minimal_pdf_bytes


@pytest.fixture
def app(tmp_path):
    """Create an isolated Flask app for frontend-backend alignment tests."""
    db_file = tmp_path / "test_alignment.db"
    application = create_app("testing")
    application.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file.as_posix()}"
    application.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    application.config["DATASET_FOLDER"] = str(tmp_path / "dataset")

    with application.app_context():
        db.create_all()
        JobRoleService.seed_sample_roles_if_needed(application.config["DATASET_FOLDER"])
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _register_and_login(client, email="align@college.edu", full_name="Align Student"):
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


def test_profile_role_datalist_and_validation_preserves_inputs(client):
    """Profile exposes backend job roles and preserves submitted values on 400 error."""
    _register_and_login(client)

    get_res = client.get("/profile")
    assert get_res.status_code == 200
    html = get_res.data.decode("utf-8")
    assert 'id="targetRoleOptions"' in html
    assert "Software Developer" in html

    bad_post = client.post(
        "/profile",
        data={
            "full_name": "Align Student Updated",
            "college_name": "Updated College",
            "cgpa": "15.5",
            "target_role": "Data Analyst",
        },
    )
    assert bad_post.status_code == 400
    err_html = bad_post.data.decode("utf-8")
    assert "Align Student Updated" in err_html
    assert "Updated College" in err_html
    assert 'value="15.5"' in err_html
    assert 'value="Data Analyst"' in err_html


def test_skill_gap_case_insensitive_and_unmatched_target_role_fallback(client):
    """Skill gap handles case-insensitive role matches and unmatched custom roles safely."""
    _register_and_login(client)
    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Align Student",
            "align@college.edu | +91 9876543210",
            "Technical Skills",
            "Python, Flask, PostgreSQL, SQL, Git, Communication",
        ]
    )
    client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(pdf_bytes), "align_cv.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    # Case-insensitive query match selects canonical role title
    ci_res = client.get("/skill-gap?role=python%20developer")
    assert ci_res.status_code == 200
    ci_html = ci_res.data.decode("utf-8")
    assert "Selected Target Role: Python Developer" in ci_html

    # Unmatched custom role falls back cleanly to first role radio checked
    unmatched_res = client.get("/skill-gap?role=Custom%20Unlisted%20Role")
    assert unmatched_res.status_code == 200
    unmatched_html = unmatched_res.data.decode("utf-8")
    assert "Custom Unlisted Role" in unmatched_html
    assert "checked" in unmatched_html


def test_end_to_end_results_recommendations_roadmap_and_dashboard_alignment(app, client):
    """Skill gap results, recommendations, roadmap, navbar, and dashboard stay aligned."""
    _register_and_login(client)
    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Align Student",
            "align@college.edu | +91 9876543210",
            "Technical Skills",
            "Python, PostgreSQL, Git, Communication",
        ]
    )
    client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(pdf_bytes), "align_cv.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    with app.app_context():
        resume_id = Resume.query.first().id
        role_id = JobRole.query.filter_by(title="Python Developer").first().id

    sg_res = client.post(
        "/analyze-skills",
        data={"resume_id": str(resume_id), "job_role_id": str(role_id)},
        follow_redirects=True,
    )
    assert sg_res.status_code == 200
    sg_html = sg_res.data.decode("utf-8")
    assert "/career-recommendations" in sg_html
    assert "/learning-roadmap" in sg_html

    rec_html = client.get("/career-recommendations").data.decode("utf-8")
    assert "Rank #1" in rec_html
    assert "/skill-gap?role=" in rec_html

    dash_html = client.get("/dashboard").data.decode("utf-8")
    assert "Not Started" in dash_html
    assert "not_started" not in dash_html

    # Authenticated top navbar (rendered on 404 page) includes Analytics link
    not_found_html = client.get("/nonexistent-page-check").data.decode("utf-8")
    assert ">Analytics<" in not_found_html
    assert 'href="/analytics"' in not_found_html or 'href="/intelligent-analytics"' in not_found_html

    # RecommendationService.generate_learning_roadmap handles IDs without cross-table collision
    with app.app_context():
        analysis = SkillGapAnalysis.query.first()
        items = RecommendationService.generate_learning_roadmap(
            analysis.student_id, analysis.id
        )
        assert len(items) > 0


def test_ajax_csrf_error_returns_json(tmp_path):
    """AJAX requests failing CSRF receive JSON 400 instead of an HTML redirect."""
    application = create_app("development")
    application.config["SQLALCHEMY_DATABASE_URI"] = (
        f"sqlite:///{(tmp_path / 'ajax_csrf.db').as_posix()}"
    )
    application.config["WTF_CSRF_ENABLED"] = True
    with application.app_context():
        db.create_all()

    csrf_client = application.test_client()
    res = csrf_client.post(
        "/contact",
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
        data={
            "full_name": "Test User",
            "email": "test@college.edu",
            "subject": "Test Subject",
            "message": "Testing CSRF JSON error handling.",
        },
    )
    assert res.status_code == 400
    payload = res.get_json()
    assert payload is not None
    assert payload["success"] is False
