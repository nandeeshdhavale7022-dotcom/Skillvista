import pytest
from sqlalchemy import inspect

from app import create_app
from models import ContactMessage, db


@pytest.fixture
def app(tmp_path):
    """Create a fresh Flask app configured for Stage 2 home page testing."""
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


def test_home_page_sections_and_branding(client):
    """Verify all required SkillVista sections and content appear on the home page."""
    res = client.get("/")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    # Branding & hero content
    assert "SkillVista" in html
    assert "Understand your resume. Prepare for the role you want." in html
    assert "Create an account" in html
    assert "Explore example roles" in html
    assert "Review the details, not just a score." in html

    # Six feature cards
    for feature in [
        "Resume parsing",
        "Quality checks",
        "Role comparison",
        "Readiness estimate",
        "Role suggestions",
        "Learning plan",
    ]:
        assert feature in html

    # Four steps
    for step in [
        "Create a profile",
        "Upload your resume",
        "Choose a role",
        "Review the report",
    ]:
        assert step in html

    # Six supported job roles
    for role in [
        "Software Developer",
        "Data Analyst",
        "Web Developer",
        "QA Tester",
        "Python Developer",
        "Machine Learning Engineer",
    ]:
        assert role in html

    # About Us statement
    assert "SkillVista brings resume parsing, role requirements, and skill-gap reports" in html
    assert "support@skillvista.edu" not in html


def test_contact_message_table_exists(app):
    """Verify contact_messages table is created in the database."""
    with app.app_context():
        tables = set(inspect(db.engine).get_table_names())
        assert "contact_messages" in tables


def test_contact_form_validation_and_persistence(app, client):
    """Verify contact form validates inputs and stores valid messages in SQLite."""
    # Invalid email rejected (standard POST)
    bad_res = client.post(
        "/contact",
        data={
            "full_name": "Rohan Verma",
            "email": "invalid-email",
            "subject": "Question",
            "message": "Hello, I have a question about the analyzer.",
        },
    )
    assert bad_res.status_code == 400
    with app.app_context():
        assert ContactMessage.query.count() == 0

    # Valid AJAX JSON submission
    ajax_res = client.post(
        "/contact",
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
        data={
            "full_name": "Rohan Verma",
            "email": "rohan@college.edu",
            "subject": "Placement Support",
            "message": "Can we use SkillVista for our final year placement training?",
        },
    )
    assert ajax_res.status_code == 201
    payload = ajax_res.get_json()
    assert payload["success"] is True

    # Valid standard form submission
    form_res = client.post(
        "/contact",
        data={
            "full_name": "Priya Nair",
            "email": "priya@college.edu",
            "subject": "Resume Upload Question",
            "message": "Does the analyzer accept both PDF and DOCX files?",
        },
        follow_redirects=True,
    )
    assert form_res.status_code == 200
    assert b"Thank you for reaching out!" in form_res.data

    with app.app_context():
        assert ContactMessage.query.count() == 2
        latest = ContactMessage.query.filter_by(email="priya@college.edu").first()
        assert latest is not None
        assert latest.subject == "Resume Upload Question"


def test_home_hero_renders_interactive_role_matcher(app, client):
    """Verify the hero role matcher renders real role tabs without fake static scores."""
    from services import JobRoleService

    with app.app_context():
        JobRoleService.seed_sample_roles_if_needed(app.config["DATASET_FOLDER"])

    res = client.get("/")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    assert 'id="heroRoleMatcher"' in html
    assert 'id="matcherSkills"' in html
    assert "78.5%" not in html
    assert "cos 0.68" not in html
    assert "Python" in html
