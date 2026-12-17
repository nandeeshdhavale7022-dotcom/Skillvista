import io
import pytest
from PyPDF2 import PdfReader

from app import create_app
from models import Student, db


@pytest.fixture
def app(tmp_path):
    application = create_app("testing")
    application.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{(tmp_path / 'resume_builder.db').as_posix()}"
    application.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    application.config["DATASET_FOLDER"] = str(tmp_path / "dataset")

    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    test_client = app.test_client()
    with app.app_context():
        student = Student(
            full_name="Asha Rao",
            email="asha@example.com",
            password_hash="test-hash",
        )
        db.session.add(student)
        db.session.commit()
        student_id = student.id

    with test_client.session_transaction() as session:
        session["student_id"] = student_id
    return test_client


def test_resume_builder_requires_login(app):
    response = app.test_client().get("/resume-builder")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_resume_builder_renders_manual_sections(client):
    response = client.get("/resume-builder")

    assert response.status_code == 200
    assert b"Resume Builder" in response.data
    assert b"Professional summary" in response.data
    assert b"Add experience" in response.data
    assert b"Download resume PDF" in response.data
    assert b"not saved to your account" in response.data


def test_resume_builder_downloads_a_pdf_with_submitted_details(client):
    response = client.post(
        "/resume-builder",
        data={
            "full_name": "Asha Rao",
            "headline": "Computer Science Student",
            "email": "asha@example.com",
            "skills": "Python, SQL",
            "experience_title": ["Developer Intern"],
            "experience_company": ["Example Labs"],
            "experience_dates": ["Summer 2025"],
            "experience_details": ["Built a reporting tool."],
            "projects_name": ["Placement Tracker"],
            "projects_link": ["https://example.com/project"],
            "projects_details": ["Created a student placement dashboard."],
            "education_degree": ["B.Tech Computer Science"],
            "education_institution": ["Engineering Institute"],
            "education_dates": ["2023 - 2027"],
            "certifications_name": ["Python Certificate"],
            "certifications_issuer": ["Example Academy"],
            "certifications_date": ["2025"],
        },
    )

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert "attachment;" in response.headers["Content-Disposition"]
    assert "Asha_Rao_resume.pdf" in response.headers["Content-Disposition"]
    pdf = PdfReader(io.BytesIO(response.data))
    text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "Asha Rao" in text
    assert "Developer Intern" in text
    assert "Placement Tracker" in text
    assert "Python Certificate" in text


def test_resume_builder_rejects_invalid_email_without_generating_a_pdf(client):
    response = client.post(
        "/resume-builder",
        data={"full_name": "Asha Rao", "email": "not-an-email"},
    )

    assert response.status_code == 400
    assert response.mimetype == "text/html"
    assert b"Enter a valid email address." in response.data
