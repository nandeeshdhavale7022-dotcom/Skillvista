import io
import pytest
from sqlalchemy import inspect

from app import create_app
from models import Resume, Student, db
from services import (
    MLAnalyzerService,
    NLPSkillService,
    RecommendationService,
    ResumeParserService,
)


@pytest.fixture
def app(tmp_path):
    """Create a fresh Flask app configured for isolated testing."""
    application = create_app("testing")
    application.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    application.config["DATASET_FOLDER"] = str(tmp_path / "dataset")

    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Provide a Flask test client."""
    return app.test_client()


def test_database_tables_created(app):
    """Verify all Stage 1 database tables exist."""
    with app.app_context():
        tables = set(inspect(db.engine).get_table_names())
        expected = {
            "students",
            "resumes",
            "job_roles",
            "skills",
            "analysis_results",
            "recommendations",
            "learning_roadmaps",
        }
        assert expected.issubset(tables)


def test_home_and_404(client):
    """Verify public home page and 404 error page."""
    home_res = client.get("/")
    assert home_res.status_code == 200
    assert b"AI-Powered Placement Skill Gap Analyzer" in home_res.data

    not_found_res = client.get("/non-existent-route")
    assert not_found_res.status_code == 404


def test_protected_routes_require_login(client):
    """Verify protected pages redirect unauthenticated users to login."""
    protected_paths = [
        "/dashboard",
        "/resume-analyzer",
        "/skill-gap",
        "/career-recommendations",
        "/learning-roadmap",
        "/profile",
        "/settings",
    ]
    for path in protected_paths:
        res = client.get(path, follow_redirects=False)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]


def test_registration_login_profile_upload_and_logout(app, client):
    """Verify end-to-end Stage 1 authentication, profile, settings, and upload flow."""
    # Weak password rejected
    bad_reg = client.post(
        "/register",
        data={
            "full_name": "Test Student",
            "email": "student@example.edu",
            "password": "short",
            "confirm_password": "short",
        },
    )
    assert bad_reg.status_code == 400

    # Valid registration
    reg_res = client.post(
        "/register",
        data={
            "full_name": "Test Student",
            "email": "student@example.edu",
            "phone": "+91 9876543210",
            "college_name": "Engineering College",
            "degree": "B.Tech",
            "department": "CSE",
            "graduation_year": "2027",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert reg_res.status_code == 200
    assert b"Account created successfully!" in reg_res.data

    with app.app_context():
        student = Student.query.filter_by(email="student@example.edu").first()
        assert student is not None
        assert student.password_hash != "Password123"
        assert student.check_password("Password123") is True

    # Invalid login
    bad_login = client.post(
        "/login",
        data={"email": "student@example.edu", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login_res = client.post(
        "/login",
        data={"email": "student@example.edu", "password": "Password123"},
        follow_redirects=True,
    )
    assert login_res.status_code == 200
    assert b"Welcome, Test Student" in login_res.data

    # Authenticated access to all pages
    for path in [
        "/dashboard",
        "/resume-analyzer",
        "/skill-gap",
        "/career-recommendations",
        "/learning-roadmap",
        "/profile",
        "/settings",
    ]:
        page = client.get(path)
        assert page.status_code == 200

    # Update profile
    prof_res = client.post(
        "/profile",
        data={
            "full_name": "Test Student Updated",
            "college_name": "Engineering College",
            "branch": "CSE",
            "graduation_year": "2027",
            "cgpa": "8.75",
            "target_role": "Backend Engineer",
        },
        follow_redirects=True,
    )
    assert prof_res.status_code == 200
    assert b"Profile updated successfully" in prof_res.data

    # Reject disallowed upload extension
    bad_upload = client.post(
        "/resume-analyzer",
        data={"resume_file": (io.BytesIO(b"binary"), "malware.exe")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert bad_upload.status_code == 200
    assert b"Unsupported file format" in bad_upload.data

    # Accept valid PDF upload (even if scanned/unreadable, Stage 5 records parse_status='unreadable')
    good_upload = client.post(
        "/resume-analyzer",
        data={"resume_file": (io.BytesIO(b"%PDF-1.4\n%%EOF"), "my_resume.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert good_upload.status_code == 200

    with app.app_context():
        saved_resume = Resume.query.first()
        assert saved_resume is not None
        assert saved_resume.original_filename == "my_resume.pdf"
        assert saved_resume.parse_status in {"parsed", "unreadable"}

    # Update settings and password
    settings_res = client.post(
        "/settings",
        data={
            "email_notifications": "on",
            "current_password": "Password123",
            "new_password": "NewPassword123",
            "confirm_new_password": "NewPassword123",
        },
        follow_redirects=True,
    )
    assert settings_res.status_code == 200
    assert b"Account settings saved successfully" in settings_res.data

    # Logout
    logout_res = client.post("/logout", follow_redirects=True)
    assert logout_res.status_code == 200
    assert b"logged out securely" in logout_res.data


def test_ai_services_are_active():
    """Verify analysis services, including career recommendations, are active."""
    assert ResumeParserService.get_status()["implemented"] is True
    assert NLPSkillService.get_status()["implemented"] is True
    assert MLAnalyzerService.get_status()["implemented"] is True
    assert RecommendationService.get_status()["implemented"] is True
