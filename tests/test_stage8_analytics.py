import io
import json
from pathlib import Path
import pytest

from app import create_app
from models import DatasetFile, JobRole, Resume, SkillGapAnalysis, Student, db
from services import DatasetAnalyticsService, JobRoleService
from tests.test_stage5_resume_analyzer import _build_minimal_pdf_bytes


@pytest.fixture
def app(tmp_path):
    """Create an isolated Flask app for Stage 8 Intelligent Data Analytics tests."""
    db_file = tmp_path / "test_stage8.db"
    application = create_app("testing")
    application.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_file.as_posix()}"
    application.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    application.config["DATASET_FOLDER"] = str(tmp_path / "dataset")
    application.config["ADMIN_EMAILS"] = {"admin@college.edu"}

    with application.app_context():
        db.create_all()
        JobRoleService.seed_sample_roles_if_needed()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Provide a Flask test client."""
    return app.test_client()


def _register_and_login(client, email="student@college.edu", full_name="Student User"):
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


def _sample_csv_bytes() -> bytes:
    """Create a realistic CSV with arbitrary custom column names, duplicates, and missing cells."""
    csv_text = (
        "role_heading,core_tech,people_skills,level_tier\n"
        'Backend Engineer,"Python, Flask, js, PostgreSQL","Communication, Teamwork",Fresher\n'
        'Backend Engineer,"Python, SQL, Flask","Communication",Fresher\n'
        'backend engineer ,"python, JavaScript, Git","",Junior\n'
        'Data Analyst,"SQL, Pandas, NumPy, Excel","Analytical Thinking",Fresher\n'
        'Data Analyst,"SQL, Pandas, NumPy, Excel","Analytical Thinking",Fresher\n'
        'ML Specialist,"Python, ml, Scikit-learn","Problem Solving",\n'
    )
    return csv_text.encode("utf-8")


def test_empty_states_and_admin_permissions(client):
    """Verify non-admin students see empty states cleanly and get 403 on admin routes."""
    _register_and_login(client, email="regular@college.edu", full_name="Regular Student")

    page = client.get("/intelligent-analytics")
    assert page.status_code == 200
    html = page.data.decode("utf-8")
    assert "No placement CSV dataset is currently loaded." in html
    assert "No student skill-gap analysis records exist yet." in html
    assert "Student View Only" in html

    # Legacy /analytics renders intelligent analytics directly (HTTP 200)
    legacy = client.get("/analytics")
    assert legacy.status_code == 200
    assert b"Intelligent Data Analytics" in legacy.data

    # Non-admin blocked from upload, mapping, and cleaning
    assert (
        client.post(
            "/analytics/upload-dataset",
            data={"dataset_file": (io.BytesIO(_sample_csv_bytes()), "jobs.csv")},
            content_type="multipart/form-data",
        ).status_code
        == 403
    )
    assert (
        client.post("/analytics/column-mapping", data={"job_role_col": "role_heading"}).status_code
        == 403
    )
    assert client.post("/analytics/clean-dataset").status_code == 403


def test_react_frontend_config_and_json_action_contract(app, client):
    _register_and_login(client, email="admin@college.edu", full_name="Admin User")
    app.config["VITE_DEV_SERVER"] = "http://127.0.0.1:5173"

    frontend_config = client.get("/analytics/frontend-config")
    assert frontend_config.status_code == 200
    config_data = frontend_config.get_json()
    assert config_data["is_admin"] is True
    assert config_data["csrf_token"]
    assert config_data["login_url"].endswith("/analytics-app")

    frontend_page = client.get("/analytics-app")
    assert frontend_page.status_code == 200
    assert b"http://127.0.0.1:5173/src/main.tsx" in frontend_page.data

    mapping_response = client.post(
        "/analytics/column-mapping",
        data={},
        headers={"Accept": "application/json"},
    )
    assert mapping_response.status_code == 400
    assert mapping_response.get_json()["success"] is False
    assert "upload a CSV dataset" in mapping_response.get_json()["message"]


def test_bundled_essential_skills_pca_endpoint(app, client, tmp_path):
    _register_and_login(client, email="pca@college.edu", full_name="PCA User")
    csv_path = tmp_path / "essential_skills_standardized.csv"
    csv_path.write_text(
        "O*NET-SOC Code,Title,Element Name,Scale ID,Data Value,"
        "Recommend Suppress,Not Relevant\n"
        "11-1001,Role A,Skill A,IM,0,N,\n"
        "11-1001,Role A,Skill B,IM,3,N,\n"
        "11-1001,Role A,Skill C,IM,1,N,\n"
        "11-1002,Role B,Skill A,IM,1,N,\n"
        "11-1002,Role B,Skill B,IM,2,N,\n"
        "11-1002,Role B,Skill C,IM,2,N,\n"
        "11-1003,Role C,Skill A,IM,2,N,\n"
        "11-1003,Role C,Skill B,IM,1,N,\n"
        "11-1003,Role C,Skill C,IM,3,N,\n",
        encoding="utf-8",
    )
    app.config["ESSENTIAL_SKILLS_CSV"] = str(csv_path)

    response = client.get("/analytics/essential-skills-pca")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["source_filename"] == csv_path.name
    assert payload["occupation_count"] == 3
    assert payload["skill_count"] == 3
    assert payload["unique_skills"] == ["Skill A", "Skill B", "Skill C"]
    assert len(payload["components"]) == 2


def test_classic_analytics_displays_supplementary_unique_skills(app, client):
    _register_and_login(client, email="unique-skills@college.edu", full_name="Skills User")
    csv_path = (
        Path(__file__).resolve().parent.parent
        / "dataset"
        / "engineering_fresher_job_qualifications.csv"
    )
    assert DatasetAnalyticsService.load_bundled_dataset_if_needed(csv_path) is True

    response = client.get("/analytics")

    assert response.status_code == 200
    html = response.data.decode("utf-8")
    assert "Unique Essential Skills (O*NET)" in html
    assert "Unique Skills from the Essential Skills Dataset" in html
    assert "Reading Comprehension" in html
    assert "Active Listening" in html


def test_bundled_dataset_is_registered_for_analytics_without_replacing_active_upload(
    app, tmp_path, client
):
    csv_path = tmp_path / "engineering_fresher_job_qualifications.csv"
    csv_path.write_text(
        "job_title,required_skills,preferred_skills,experience_required,"
        "additional_qualifications\n"
        "Data Analyst,SQL | Python,Power BI,0-1 years,Statistics\n"
        "Data Analyst,SQL | Excel,Tableau,0-1 years,Data analysis\n",
        encoding="utf-8",
    )

    with app.app_context():
        assert DatasetAnalyticsService.load_bundled_dataset_if_needed(csv_path) is True
        bundled = DatasetAnalyticsService.get_active_dataset()
        assert bundled is not None
        assert bundled.uploaded_by_id is None
        assert bundled.row_count == 2
        assert bundled.column_mapping.job_role_col == "job_title"
        assert (
            bundled.column_mapping.required_technical_skills_col
            == "required_skills"
        )
        assert bundled.column_mapping.soft_skills_col is None
        overview = json.loads(bundled.analysis_record.overview_json)
        assert overview["total_records"] == 2
        assert overview["unique_job_roles"] == 1

        _register_and_login(client)
        analytics_page = client.get("/intelligent-analytics")
        assert analytics_page.status_code == 200
        assert b"engineering_fresher_job_qualifications.csv" in analytics_page.data
        assert b"No placement CSV dataset is currently loaded." not in analytics_page.data

        bundled.column_mapping.soft_skills_col = "stale_column"
        db.session.commit()
        assert DatasetAnalyticsService.load_bundled_dataset_if_needed(csv_path) is False
        assert bundled.column_mapping.soft_skills_col is None

        bundled.is_active = False
        uploaded_path = tmp_path / "admin_upload.csv"
        uploaded_path.write_text("role\nManual role\n", encoding="utf-8")
        uploaded = DatasetFile(
            original_filename="admin_upload.csv",
            stored_filename="admin_upload.csv",
            file_path=str(uploaded_path),
            is_active=True,
        )
        db.session.add(uploaded)
        db.session.commit()

        assert DatasetAnalyticsService.load_bundled_dataset_if_needed(csv_path) is False
        assert DatasetAnalyticsService.get_active_dataset().id == uploaded.id


def test_admin_csv_upload_validation_and_empty_csv_handling(app, client):
    """Verify admin CSV validation rejects non-CSV and empty CSV files."""
    _register_and_login(client, email="admin@college.edu", full_name="Admin User")

    # Reject non-CSV
    bad_ext = client.post(
        "/analytics/upload-dataset",
        data={"dataset_file": (io.BytesIO(b"hello"), "data.xlsx")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert bad_ext.status_code == 200
    assert b"Only CSV files (.csv) are allowed" in bad_ext.data

    # Reject empty 0-byte CSV
    empty_zero = client.post(
        "/analytics/upload-dataset",
        data={"dataset_file": (io.BytesIO(b""), "empty.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert empty_zero.status_code == 200
    assert b"empty (0 bytes)" in empty_zero.data

    # Reject header-only CSV (0 data rows)
    headers_only = client.post(
        "/analytics/upload-dataset",
        data={"dataset_file": (io.BytesIO(b"col_a,col_b\n"), "headers_only.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert headers_only.status_code == 200
    assert b"contains no data rows" in headers_only.data

    with app.app_context():
        assert DatasetFile.query.count() == 0


def test_admin_upload_mapping_analytics_quality_and_cleaned_copy(app, client):
    """Verify arbitrary CSV schema mapping, skill normalization, quality checks, and cleaned copy."""
    _register_and_login(client, email="admin@college.edu", full_name="Admin User")

    upload_res = client.post(
        "/analytics/upload-dataset",
        data={"dataset_file": (io.BytesIO(_sample_csv_bytes()), "placement_jobs.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert upload_res.status_code == 200
    assert b"placement_jobs.csv" in upload_res.data
    assert b"role_heading" in upload_res.data

    # Preview API returns actual CSV columns & rows
    preview_res = client.get("/analytics/dataset-preview?page=1&per_page=3")
    assert preview_res.status_code == 200
    preview = preview_res.get_json()
    assert preview["available"] is True
    assert preview["columns"] == ["role_heading", "core_tech", "people_skills", "level_tier"]
    assert len(preview["rows"]) == 3
    assert preview["total_rows"] == 6

    # Configure column mapping (leaving preferred_skills_col & job_description_col unmapped)
    map_res = client.post(
        "/analytics/column-mapping",
        data={
            "job_role_col": "role_heading",
            "required_technical_skills_col": "core_tech",
            "soft_skills_col": "people_skills",
            "experience_level_col": "level_tier",
            "preferred_skills_col": "",
            "job_description_col": "",
        },
        follow_redirects=True,
    )
    assert map_res.status_code == 200
    assert b"Column mappings saved" in map_res.data

    # Overview API
    overview = client.get("/analytics/dataset-overview").get_json()["overview"]
    assert overview["total_records"] == 6
    assert overview["total_columns"] == 4
    assert overview["duplicate_rows_count"] == 1
    assert overview["total_missing_values"] == 2

    # Skill Frequency API (js + JavaScript normalized, ml -> Machine Learning, PostgreSQL != SQL)
    skills_data = client.get("/analytics/skill-frequency").get_json()
    tech_counts = {item["name"]: item["count"] for item in skills_data["top_technical_skills"]}
    assert tech_counts["Python"] == 4
    assert tech_counts["JavaScript"] == 2
    assert tech_counts["Machine Learning"] == 1
    assert tech_counts["PostgreSQL"] == 1
    assert tech_counts["SQL"] == 3

    soft_counts = {item["name"]: item["count"] for item in skills_data["top_soft_skills"]}
    assert soft_counts["Communication"] == 2

    # Job Role Analysis API with role filter
    role_data = client.get("/analytics/job-role-analysis?role=Backend%20Engineer").get_json()
    assert role_data["available"] is True
    assert role_data["selected_role"] == "Backend Engineer"
    assert len(role_data["selected_role_skills"]) > 0

    # Data Quality API
    quality = client.get("/analytics/data-quality").get_json()
    assert quality["total_missing_values"] == 2
    assert quality["duplicate_rows_count"] == 1
    assert len(quality["inconsistent_roles"]) >= 1
    assert len(quality["inconsistent_skills"]) >= 1

    # Separate cleaned copy preserves original CSV untouched
    with app.app_context():
        ds = DatasetFile.query.filter_by(is_active=True).first()
        original_content = Path(ds.file_path).read_text(encoding="utf-8")

    clean_res = client.post("/analytics/clean-dataset", follow_redirects=True)
    assert clean_res.status_code == 200
    assert b"Original uploaded dataset was not modified" in clean_res.data

    with app.app_context():
        ds = DatasetFile.query.filter_by(is_active=True).first()
        assert Path(ds.file_path).read_text(encoding="utf-8") == original_content
        assert ds.cleaned_file_path and Path(ds.cleaned_file_path).is_file()

    recompute_res = client.post(
        "/analytics/recompute",
        follow_redirects=True,
    )
    assert recompute_res.status_code == 200
    assert b"Dataset analytics recomputed" in recompute_res.data

    original_download = client.get("/analytics/download/original")
    assert original_download.status_code == 200
    assert original_download.headers["Content-Type"].startswith("text/csv")
    assert original_download.headers["Content-Disposition"].find("placement_jobs.csv") >= 0

    cleaned_download = client.get("/analytics/download/cleaned")
    assert cleaned_download.status_code == 200
    assert cleaned_download.headers["Content-Type"].startswith("text/csv")


def test_student_skill_gap_analytics_anonymized_aggregates(app, client):
    """Verify student skill-gap analytics aggregates real data without exposing PII."""
    _register_and_login(client, email="private_student@college.edu", full_name="Private Name")
    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Private Name",
            "private_student@college.edu | 9876543210",
            "Technical Skills",
            "Python, Flask, Git, Communication",
        ]
    )
    client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(pdf_bytes), "private_cv.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    with app.app_context():
        resume_id = Resume.query.first().id
        role_id = JobRole.query.filter_by(title="Python Developer").first().id

    client.post(
        "/analyze-skills",
        data={"resume_id": str(resume_id), "job_role_id": str(role_id)},
        follow_redirects=True,
    )

    sg_res = client.get("/analytics/student-skill-gaps")
    assert sg_res.status_code == 200
    sg_data = sg_res.get_json()
    assert sg_data["has_data"] is True
    assert sg_data["total_analyses"] == 1
    assert sg_data["average_readiness_score"] is not None
    assert len(sg_data["top_missing_skills"]) > 0
    assert sg_data["roles_selected"][0]["role"] == "Python Developer"

    # Ensure no private student PII appears in analytics payload or page
    serialized = str(sg_data)
    assert "private_student@college.edu" not in serialized
    assert "Private Name" not in serialized
    assert "private_cv.pdf" not in serialized
