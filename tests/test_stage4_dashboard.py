import json
import pytest

from app import create_app
from models import (
    AnalysisResult,
    JobRole,
    LearningRoadmap,
    Recommendation,
    Resume,
    SkillGapAnalysis,
    Student,
    db,
)


@pytest.fixture
def app(tmp_path):
    """Create a fresh Flask app backed by a temporary SQLite file."""
    db_file = tmp_path / "test_dashboard.db"
    application = create_app("testing")
    application.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file.as_posix()}"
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


def _register_and_login(client, email="meera@college.edu", full_name="Meera Iyer"):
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
    return client.post(
        "/login",
        data={"email": email, "password": "Password123"},
        follow_redirects=True,
    )


def test_1_2_5_dashboard_login_name_and_logout(client):
    """Tests 1, 2 & 5: Dashboard opens after login, displays student name, and logout works."""
    login_res = _register_and_login(client, full_name="Meera Iyer")
    assert login_res.status_code == 200
    html = login_res.data.decode("utf-8")
    assert "Welcome back, Meera Iyer!" in html
    assert "Track your career readiness, improve your skills and prepare for your dream job." in html
    assert "Upload Resume" in html

    # Logout works and blocks subsequent dashboard access
    logout_res = client.post("/logout", follow_redirects=True)
    assert logout_res.status_code == 200
    assert b"logged out securely" in logout_res.data

    after = client.get("/dashboard", follow_redirects=False)
    assert after.status_code == 302
    assert "/login" in after.headers["Location"]


def test_3_dashboard_routes_protected(client):
    """Test 3: Dashboard, analytics, role selection, and charts API require authentication."""
    for path in ["/dashboard", "/analytics", "/api/dashboard/charts"]:
        res = client.get(path, follow_redirects=False)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]

    role_res = client.post(
        "/dashboard/select-role",
        data={"job_role": "Software Developer"},
        follow_redirects=False,
    )
    assert role_res.status_code == 302
    assert "/login" in role_res.headers["Location"]


def test_4_all_sidebar_navigation_links_work(client):
    """Test 4: Every sidebar navigation destination responds cleanly when authenticated."""
    _register_and_login(client)
    sidebar_paths = [
        "/dashboard",
        "/resume-analyzer",
        "/resume-builder",
        "/skill-gap",
        "/career-recommendations",
        "/learning-roadmap",
        "/analytics",
        "/profile",
        "/settings",
    ]
    for path in sidebar_paths:
        res = client.get(path)
        assert res.status_code == 200


def test_6_7_empty_states_and_chart_api_empty_data(client):
    """Tests 6 & 7: New student sees honest empty states and empty Chart.js payload."""
    _register_and_login(client)

    dash_html = client.get("/dashboard").data.decode("utf-8")
    assert "Not Analyzed" in dash_html
    assert "No skills overview available yet." in dash_html
    assert "No activity recorded yet." in dash_html
    assert "No personalized recommendations yet." in dash_html

    charts_res = client.get("/api/dashboard/charts")
    assert charts_res.status_code == 200
    payload = charts_res.get_json()
    assert payload["has_analysis"] is False
    assert payload["readiness"]["available"] is False
    assert payload["skill_distribution"]["available"] is False
    assert payload["matched_vs_missing"]["available"] is False
    assert payload["job_role_comparison"]["available"] is False


def test_dashboard_ignores_stale_analyses_without_an_active_resume(app, client):
    """Previously deleted resumes must not leave old analysis metrics on the dashboard."""
    _register_and_login(client)

    with app.app_context():
        student = Student.query.filter_by(email="meera@college.edu").first()
        analysis = AnalysisResult(
            student_id=student.id,
            resume_id=999,
            readiness_score=80,
            status="completed",
        )
        stale_gap = SkillGapAnalysis(
            student_id=student.id,
            resume_id=999,
            job_role_title="Software Developer",
            readiness_score=80,
        )
        db.session.add_all([analysis, stale_gap])
        db.session.flush()
        db.session.add(
            Recommendation(
                student_id=student.id,
                analysis_result_id=analysis.id,
                recommended_role_title="Software Developer",
                match_score=80,
                rationale="Stale recommendation",
            )
        )
        db.session.add(
            LearningRoadmap(
                student_id=student.id,
                analysis_result_id=analysis.id,
                skill_name="Docker",
                milestone_title="Learn Docker",
                resource_type="Course",
            )
        )
        db.session.commit()

    dashboard = client.get("/dashboard").data.decode("utf-8")
    assert "Not Analyzed" in dashboard
    assert "Latest Analyzed Role:" not in dashboard
    assert "Stale recommendation" not in dashboard

    charts = client.get("/api/dashboard/charts").get_json()
    assert charts["has_analysis"] is False
    assert charts["job_role_comparison"]["available"] is False


def test_6_7_dashboard_loads_real_student_data_and_isolates_accounts(app, client):
    """Tests 6 & 7: Dashboard & Chart API load only the logged-in student's real DB data."""
    _register_and_login(client, email="student_a@college.edu", full_name="Student A")

    with app.app_context():
        student_a = Student.query.filter_by(email="student_a@college.edu").first()
        student_b = Student(
            full_name="Student B",
            email="student_b@college.edu",
            phone="+91 9999999999",
            college_name="Other College",
            degree="B.Tech",
            department="IT",
            graduation_year=2027,
        )
        student_b.set_password("OtherPass123")
        db.session.add(student_b)
        db.session.flush()

        role = JobRole.query.filter_by(title="Python Developer").first()
        if role is None:
            role = JobRole(title="Python Developer", category="Backend")
            db.session.add(role)
            db.session.flush()

        resume_a = Resume(
            student_id=student_a.id,
            original_filename="student_a_cv.pdf",
            stored_filename="a_cv.pdf",
            file_path="uploads/a_cv.pdf",
            file_type="pdf",
            file_size_bytes=2048,
            parse_status="parsed",
        )
        db.session.add(resume_a)
        db.session.flush()

        analysis_a = AnalysisResult(
            student_id=student_a.id,
            resume_id=resume_a.id,
            job_role_id=role.id,
            readiness_score=75.0,
            matched_skills_json=json.dumps(
                [
                    {"name": "Python", "category": "technical"},
                    {"name": "Flask", "category": "technical"},
                    {"name": "Communication", "category": "soft"},
                ]
            ),
            missing_skills_json=json.dumps([{"name": "Docker", "category": "technical"}]),
            status="completed",
        )
        db.session.add(analysis_a)

        rec_a = Recommendation(
            student_id=student_a.id,
            job_role_id=role.id,
            recommended_role_title="Python Developer",
            match_score=75.0,
            rationale="Strong Python & Flask fundamentals.",
            priority_rank=1,
        )
        roadmap_a = LearningRoadmap(
            student_id=student_a.id,
            skill_name="Docker",
            milestone_title="Containerize Flask Applications",
            resource_type="Course",
            phase_order=1,
        )
        # Student B private record that must never leak to Student A
        rec_b = Recommendation(
            student_id=student_b.id,
            recommended_role_title="Secret Role B",
            match_score=99.0,
            priority_rank=1,
        )
        db.session.add_all([rec_a, roadmap_a, rec_b])
        db.session.commit()

    dash_html = client.get("/dashboard").data.decode("utf-8")
    assert "75.0%" in dash_html
    assert "student_a_cv.pdf" in dash_html
    assert "Containerize Flask Applications" in dash_html
    assert "Secret Role B" not in dash_html

    charts = client.get("/api/dashboard/charts").get_json()
    assert charts["has_analysis"] is True
    assert charts["readiness"]["score"] == 75.0
    assert charts["skill_distribution"]["counts"] == [2, 1]
    assert charts["matched_vs_missing"]["counts"] == [3, 1]
    assert charts["job_role_comparison"]["labels"] == ["Python Developer"]


def test_job_role_card_selection_updates_target_role(app, client):
    """Verify clicking a job role card saves target_role and navigates to /skill-gap."""
    _register_and_login(client, email="rolecheck@college.edu", full_name="Role Checker")

    res = client.post(
        "/dashboard/select-role",
        data={"job_role": "Data Analyst"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert "Selected Target Role:" in html
    assert "Data Analyst" in html

    with app.app_context():
        student = Student.query.filter_by(email="rolecheck@college.edu").first()
        assert student.target_role == "Data Analyst"
