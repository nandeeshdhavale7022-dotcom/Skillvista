import io
import json
import re
import urllib.error

import pytest

from app import create_app
from models import JobRole, LearningRoadmap, Recommendation, SkillGapAnalysis, Student, db
from services import CareerChatService, JobRoleService
from tests.test_stage5_resume_analyzer import _build_minimal_pdf_bytes


@pytest.fixture
def app(tmp_path):
    """Create a fresh Flask app backed by a temporary SQLite file."""
    db_file = tmp_path / "test_chat.db"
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


def _register_and_login(client, email="chat@college.edu", full_name="Kavya Nair"):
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


def test_chat_widget_renders_and_validates_payload(client):
    """Home page includes chat widget and /api/chat validates empty/oversized messages."""
    home_html = client.get("/").data.decode("utf-8")
    assert 'id="svChatRoot"' in home_html
    assert 'id="svChatPanel"' in home_html

    empty_res = client.post("/api/chat", json={"message": "   "})
    assert empty_res.status_code == 400
    assert empty_res.get_json()["success"] is False

    long_res = client.post("/api/chat", json={"message": "a" * 1005})
    assert long_res.status_code == 400
    assert long_res.get_json()["success"] is False


def test_guest_chat_answers_scoring_and_role_questions(client):
    """Guest users can ask about scoring methodology and catalog roles safely."""
    score_res = client.post("/api/chat", json={"message": "How does readiness scoring work?"})
    assert score_res.status_code == 200
    score_payload = score_res.get_json()
    assert score_payload["success"] is True
    assert score_payload["mode"] == "rubric"
    assert "TF-IDF cosine similarity" in score_payload["reply"]

    role_res = client.post("/api/chat", json={"message": "Tell me about Python Developer"})
    assert role_res.status_code == 200
    role_payload = role_res.get_json()
    assert "Python Developer" in role_payload["reply"]
    assert "Python" in role_payload["reply"]


def test_authenticated_chat_uses_only_student_records(app, client):
    """Authenticated student chat reflects real resume, gap, roadmap, and stays isolated."""
    _register_and_login(client)

    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Kavya Nair",
            "chat@college.edu | +91 9876543210",
            "Technical Skills",
            "Python, Flask, PostgreSQL, Git, Communication",
        ]
    )
    client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(pdf_bytes), "kavya_cv.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    with app.app_context():
        student = Student.query.filter_by(email="chat@college.edu").first()
        other = Student(
            full_name="Private Other",
            email="other_chat@college.edu",
            password_hash="x",
        )
        db.session.add(other)
        db.session.flush()

        role = JobRole.query.filter_by(title="Python Developer").first()
        gap = SkillGapAnalysis(
            student_id=student.id,
            resume_id=student.resumes.first().id,
            job_role_id=role.id,
            job_role_title="Python Developer",
            matched_skills_json=json.dumps([{"name": "Python"}, {"name": "Flask"}]),
            partially_matched_skills_json=json.dumps([{"name": "SQL"}]),
            missing_skills_json=json.dumps([{"name": "Docker"}, {"name": "Pytest"}]),
            total_required_count=5,
            matched_count=2,
            partial_count=1,
            missing_count=2,
            skill_gap_percentage=40.0,
            readiness_score=50.0,
        )
        rec = Recommendation(
            student_id=student.id,
            job_role_id=role.id,
            recommended_role_title="Python Developer",
            match_score=74.0,
            priority_rank=1,
        )
        roadmap = LearningRoadmap(
            student_id=student.id,
            skill_name="Docker",
            milestone_title="Build a containerized Flask service",
            phase_order=1,
            estimated_hours=6,
            completion_status="in_progress",
        )
        other_rec = Recommendation(
            student_id=other.id,
            recommended_role_title="Secret Role Z",
            match_score=99.0,
            priority_rank=1,
        )
        db.session.add_all([gap, rec, roadmap, other_rec])
        db.session.commit()

    gap_res = client.post("/api/chat", json={"message": "What skills am I missing?"})
    assert gap_res.status_code == 200
    gap_reply = gap_res.get_json()["reply"]
    assert "Python Developer" in gap_reply
    assert "50.0%" in gap_reply
    assert "Docker" in gap_reply
    assert "Secret Role Z" not in gap_reply

    study_res = client.post("/api/chat", json={"message": "What should I study next?"})
    assert study_res.status_code == 200
    assert "Build a containerized Flask service" in study_res.get_json()["reply"]

    resume_res = client.post("/api/chat", json={"message": "Review my resume quality"})
    assert resume_res.status_code == 200
    assert "kavya_cv.pdf" in resume_res.get_json()["reply"]

    rec_res = client.post("/api/chat", json={"message": "Which roles fit me best?"})
    assert rec_res.status_code == 200
    rec_reply = rec_res.get_json()["reply"]
    assert "Python Developer" in rec_reply
    assert "Secret Role Z" not in rec_reply


def test_optional_llm_and_fallback_behavior(app, client, monkeypatch):
    """Configured LLM answers when healthy and falls back cleanly on network errors."""
    app.config["GEMINI_API_KEY"] = "test-key"
    app.config["GEMINI_MODEL"] = "gemini-2.5-flash"

    monkeypatch.setattr(
        CareerChatService,
        "_call_gemini",
        staticmethod(lambda api_key, model, sys_p, hist, msg: "Focus on Pytest and Docker first."),
    )
    ok_res = client.post("/api/chat", json={"message": "What should I focus on?"})
    assert ok_res.status_code == 200
    ok_data = ok_res.get_json()
    assert ok_data["mode"] == "llm"
    assert ok_data["engine_label"] == "gemini-2.5-flash"
    assert "Pytest and Docker" in ok_data["reply"]

    def _fail_gemini(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(CareerChatService, "_call_gemini", staticmethod(_fail_gemini))
    fb_res = client.post("/api/chat", json={"message": "How does readiness scoring work?"})
    assert fb_res.status_code == 200
    fb_data = fb_res.get_json()
    assert fb_data["mode"] == "rubric_fallback"
    assert "TF-IDF cosine similarity" in fb_data["reply"]


def test_chat_endpoint_enforces_csrf_when_enabled(tmp_path):
    """POST /api/chat requires a valid CSRF token when WTF_CSRF_ENABLED is True."""
    application = create_app("development")
    application.config["SQLALCHEMY_DATABASE_URI"] = (
        f"sqlite:///{(tmp_path / 'chat_csrf.db').as_posix()}"
    )
    application.config["WTF_CSRF_ENABLED"] = True
    with application.app_context():
        db.create_all()

    csrf_client = application.test_client()
    blocked = csrf_client.post(
        "/api/chat",
        headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
        json={"message": "Hello"},
    )
    assert blocked.status_code == 400
    assert blocked.get_json()["success"] is False

    home_html = csrf_client.get("/").data.decode("utf-8")
    match = re.search(r'id="svChatCsrf"\s+value="([^"]+)"', home_html)
    assert match is not None
    token = match.group(1)

    allowed = csrf_client.post(
        "/api/chat",
        headers={
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/json",
            "X-CSRFToken": token,
        },
        json={"message": "How does readiness scoring work?"},
    )
    assert allowed.status_code == 200
    assert allowed.get_json()["success"] is True
