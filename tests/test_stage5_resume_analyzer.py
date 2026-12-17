import io
import json
from pathlib import Path
import docx
import pytest

from app import create_app
from models import (
    AnalysisResult,
    LearningRoadmap,
    Recommendation,
    Resume,
    SkillGapAnalysis,
    Student,
    db,
)


def _build_minimal_pdf_bytes(lines: list[str] | None = None) -> bytes:
    """Construct a valid minimal single-page PDF containing optional readable text lines."""
    stream_lines = ["BT", "/F1 11 Tf", "50 750 Td", "14 TL"]
    for idx, line in enumerate(lines or []):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            stream_lines.append(f"({escaped}) Tj")
        else:
            stream_lines.append(f"T* ({escaped}) Tj")
    stream_lines.append("ET")
    stream_bytes = "\n".join(stream_lines).encode("latin-1", errors="ignore")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(pdf)


def _build_sample_docx_bytes(paragraphs: list[str]) -> bytes:
    """Construct a genuine DOCX document in memory using python-docx."""
    doc = docx.Document()
    for text in paragraphs:
        doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


@pytest.fixture
def app(tmp_path):
    """Create an isolated Flask app for Stage 5 resume analyzer tests."""
    db_file = tmp_path / "test_stage5.db"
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


def _register_and_login(client, email="kavya@college.edu", full_name="Kavya Rao"):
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


def test_unauthenticated_resume_routes_redirect(client):
    """Unauthenticated users cannot upload, view results, history, or delete resumes."""
    assert client.get("/resume-analyzer", follow_redirects=False).status_code == 302
    assert client.get("/resume-history", follow_redirects=False).status_code == 302
    assert client.get("/resume-results/1", follow_redirects=False).status_code == 302
    assert (
        client.post(
            "/upload-resume",
            data={"resume_file": (io.BytesIO(_build_minimal_pdf_bytes(["Hello"])), "cv.pdf")},
            content_type="multipart/form-data",
            follow_redirects=False,
        ).status_code
        == 302
    )
    assert client.post("/delete-resume/1", follow_redirects=False).status_code == 302


def test_valid_pdf_upload_extraction_quality_and_dashboard(app, client):
    """Upload a valid PDF, extract info/skills, compute quality, persist, and show on dashboard."""
    _register_and_login(client)

    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Kavya Rao",
            "kavya.rao@college.edu | +91 9876543210",
            "Education",
            "B.Tech in Computer Science, ABC Institute of Technology, CGPA 8.9 (2027)",
            "Technical Skills",
            "Python, Flask, SQL, JavaScript, HTML5, CSS3, Git, Communication, Teamwork",
            "Projects",
            "Placement Skill Gap Analyzer using Python, Flask, SQLite, and Scikit-learn.",
            "E-Commerce Storefront built with HTML5, CSS3, and JavaScript.",
            "Experience",
            "Software Engineering Intern at TechCorp - Built REST API endpoints and unit tests with Pytest.",
            "Certifications",
            "Python for Data Science - Coursera Certification",
            "Additional summary detailing problem solving, leadership, and system architecture experience across university hackathons and capstone projects.",
        ]
    )

    res = client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(pdf_bytes), "kavya_resume.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert "Resume Analysis Report" in html
    assert "kavya_resume.pdf" in html
    assert "Kavya Rao" in html
    assert "kavya.rao@college.edu" in html
    assert "Python" in html
    assert "Flask" in html
    assert "Communication" in html
    assert "indicative structural and content assessment" in html

    with app.app_context():
        resume = Resume.query.first()
        assert resume is not None
        assert resume.parse_status == "parsed"
        assert resume.quality_score is not None and resume.quality_score >= 85.0
        assert Path(resume.file_path).is_file()

        analysis = AnalysisResult.query.filter_by(resume_id=resume.id).first()
        assert analysis is not None
        assert analysis.status == "resume_analyzed"
        assert analysis.quality_score == resume.quality_score

    # Verify dashboard displays extracted resume info & quality score
    dash_html = client.get("/dashboard").data.decode("utf-8")
    assert "kavya_resume.pdf" in dash_html
    assert "Python" in dash_html
    assert "Resume Quality:" in dash_html


def test_valid_docx_upload_and_history_and_delete(app, client):
    """Upload a valid DOCX, inspect resume history, and delete it cleanly."""
    _register_and_login(client)

    docx_bytes = _build_sample_docx_bytes(
        [
            "Rohan Deshmukh",
            "rohan.d@college.edu | 9876501234",
            "Education",
            "B.E. Information Technology, XYZ University, 2026",
            "Skills",
            "Java, SQL, MySQL, Selenium, Pytest, Problem Solving",
            "Projects",
            "Automated QA Test Suite using Selenium and Pytest for web applications.",
        ]
    )

    upload_res = client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(docx_bytes), "rohan_cv.docx")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert upload_res.status_code == 200
    html = upload_res.data.decode("utf-8")
    assert "rohan_cv.docx" in html
    assert "Selenium" in html
    assert "Work Experience / Internships" in html  # Missing section detected honestly

    history_html = client.get("/resume-history").data.decode("utf-8")
    assert "rohan_cv.docx" in history_html

    with app.app_context():
        resume = Resume.query.first()
        assert resume is not None
        resume_id = resume.id
        stored_path = Path(resume.file_path)
        assert stored_path.is_file()
        analysis = AnalysisResult(
            student_id=resume.student_id,
            resume_id=resume.id,
            readiness_score=80,
            matched_skills_json=json.dumps([{"name": "Python", "category": "technical"}]),
            missing_skills_json=json.dumps([{"name": "Docker", "category": "technical"}]),
            status="completed",
        )
        db.session.add(analysis)
        db.session.flush()
        db.session.add_all(
            [
                SkillGapAnalysis(
                    student_id=resume.student_id,
                    resume_id=resume.id,
                    job_role_title="Software Developer",
                    readiness_score=80,
                    matched_skills_json=json.dumps(
                        [{"name": "Python", "category": "technical"}]
                    ),
                    missing_skills_json=json.dumps(
                        [{"name": "Docker", "category": "technical"}]
                    ),
                ),
                Recommendation(
                    student_id=resume.student_id,
                    analysis_result_id=analysis.id,
                    recommended_role_title="Software Developer",
                    match_score=80,
                    rationale="Matched skills",
                ),
                LearningRoadmap(
                    student_id=resume.student_id,
                    analysis_result_id=analysis.id,
                    skill_name="Docker",
                    milestone_title="Learn Docker",
                    resource_type="Course",
                ),
            ]
        )
        db.session.commit()

    del_res = client.post(
        f"/delete-resume/{resume_id}",
        data={"next_page": "history"},
        follow_redirects=True,
    )
    assert del_res.status_code == 200
    assert b"were deleted" in del_res.data

    with app.app_context():
        assert Resume.query.count() == 0
        assert AnalysisResult.query.count() == 0
        assert SkillGapAnalysis.query.count() == 0
        assert Recommendation.query.count() == 0
        assert LearningRoadmap.query.count() == 0
        assert not stored_path.exists()

    dashboard_html = client.get("/dashboard").data.decode("utf-8")
    assert "Not Analyzed" in dashboard_html
    assert "Latest Analyzed Role:" not in dashboard_html


def test_reject_unsupported_spoofed_and_oversized_files(app, client):
    """Reject unsupported extensions, spoofed file bytes, and files > 5 MB."""
    _register_and_login(client)

    # Unsupported extension
    bad_ext = client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(b"hello"), "script.exe")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert bad_ext.status_code == 200
    assert b"Unsupported file format" in bad_ext.data

    # Spoofed PDF extension with non-PDF content
    spoofed_pdf = client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(b"MZ_FAKE_EXE_PAYLOAD"), "fake.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert spoofed_pdf.status_code == 200
    assert b"Invalid PDF file signature" in spoofed_pdf.data

    # Spoofed DOCX extension with plain text
    spoofed_docx = client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(b"not a zip archive"), "fake.docx")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert spoofed_docx.status_code == 200
    assert b"Invalid DOCX" in spoofed_docx.data

    # Oversized > 5 MB file
    oversized = b"%PDF-1.4\n" + (b"A" * (5 * 1024 * 1024 + 512))
    big_res = client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(oversized), "huge.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert big_res.status_code == 200
    assert b"5 MB" in big_res.data or b"exceeds the maximum allowed size" in big_res.data

    with app.app_context():
        assert Resume.query.count() == 0


def test_empty_or_scanned_pdf_handled_honestly(app, client):
    """Scanned/empty PDFs fail extraction cleanly without fake skills or quality scores."""
    _register_and_login(client)

    empty_pdf = _build_minimal_pdf_bytes([])
    res = client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(empty_pdf), "scanned_blank.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    html = res.data.decode("utf-8")
    assert "Text Extraction Unsuccessful" in html
    assert "scanned" in html.lower() or "no readable text" in html.lower()

    with app.app_context():
        resume = Resume.query.first()
        assert resume is not None
        assert resume.parse_status == "unreadable"
        assert resume.quality_score is None
        assert AnalysisResult.query.count() == 0


def test_student_cannot_access_another_students_resume(app, client):
    """Ensure strict ownership check returns 403 for another student's resume."""
    _register_and_login(client, email="owner@college.edu", full_name="Owner Student")
    pdf_bytes = _build_minimal_pdf_bytes(
        [
            "Owner Student",
            "owner@college.edu | 9998887776",
            "Skills",
            "Python, Flask, SQL",
        ]
    )
    client.post(
        "/upload-resume",
        data={"resume_file": (io.BytesIO(pdf_bytes), "owner_cv.pdf")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )

    with app.app_context():
        owner_resume_id = Resume.query.first().id

    client.post("/logout", follow_redirects=True)
    _register_and_login(client, email="intruder@college.edu", full_name="Other Student")

    view_attempt = client.get(f"/resume-results/{owner_resume_id}")
    assert view_attempt.status_code == 403

    delete_attempt = client.post(f"/delete-resume/{owner_resume_id}")
    assert delete_attempt.status_code == 403

    with app.app_context():
        assert Resume.query.count() == 1
