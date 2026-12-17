import pytest
from sqlalchemy import inspect

from app import create_app
from models import Student, db


@pytest.fixture
def app(tmp_path):
    """Create a fresh Flask app backed by a temporary SQLite database file."""
    db_file = tmp_path / "test_auth.db"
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


def _valid_registration_payload(**overrides):
    data = {
        "full_name": "Aarav Kulkarni",
        "email": "aarav@engineering.edu",
        "phone": "+91 9876543210",
        "college_name": "National Engineering Institute",
        "degree": "B.Tech",
        "department": "Computer Science",
        "graduation_year": "2027",
        "password": "StrongPass123",
        "confirm_password": "StrongPass123",
    }
    data.update(overrides)
    return data


def test_student_table_has_stage3_columns(app):
    """Verify Student model includes all required Stage 3 columns."""
    with app.app_context():
        cols = {col["name"] for col in inspect(db.engine).get_columns("students")}
        required = {
            "id",
            "full_name",
            "email",
            "phone",
            "college_name",
            "degree",
            "department",
            "graduation_year",
            "password_hash",
            "created_at",
        }
        assert required.issubset(cols)


def test_1_successful_registration_and_9_database_persistence(app, client):
    """Test 1 & 9: Successful registration persists all fields securely in SQLite."""
    res = client.post(
        "/register",
        data=_valid_registration_payload(),
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Account created successfully!" in res.data

    with app.app_context():
        student = Student.query.filter_by(email="aarav@engineering.edu").first()
        assert student is not None
        assert student.full_name == "Aarav Kulkarni"
        assert student.phone == "+91 9876543210"
        assert student.college_name == "National Engineering Institute"
        assert student.degree == "B.Tech"
        assert student.department == "Computer Science"
        assert student.graduation_year == 2027
        assert student.password_hash != "StrongPass123"
        assert student.check_password("StrongPass123") is True
        assert student.created_at is not None


def test_2_duplicate_email_registration(client):
    """Test 2: Duplicate email registration is prevented."""
    first = client.post("/register", data=_valid_registration_payload(), follow_redirects=True)
    assert first.status_code == 200

    duplicate = client.post("/register", data=_valid_registration_payload())
    assert duplicate.status_code == 400
    assert b"already exists" in duplicate.data


def test_3_invalid_email_registration(client):
    """Test 3: Invalid email format is rejected."""
    res = client.post(
        "/register",
        data=_valid_registration_payload(email="not-an-email"),
    )
    assert res.status_code == 400
    assert b"Please enter a valid email address." in res.data


def test_4_password_mismatch_registration(client):
    """Test 4: Password mismatch is rejected."""
    res = client.post(
        "/register",
        data=_valid_registration_payload(confirm_password="DifferentPass123"),
    )
    assert res.status_code == 400
    assert b"Passwords do not match." in res.data


def test_5_successful_login_and_6_incorrect_password(client):
    """Test 5 & 6: Valid login redirects to dashboard; wrong password fails with 401."""
    client.post("/register", data=_valid_registration_payload(), follow_redirects=True)

    wrong = client.post(
        "/login",
        data={"email": "aarav@engineering.edu", "password": "WrongPassword9"},
    )
    assert wrong.status_code == 401
    assert b"Invalid email address or password." in wrong.data

    ok = client.post(
        "/login",
        data={
            "email": "aarav@engineering.edu",
            "password": "StrongPass123",
            "remember_me": "on",
        },
        follow_redirects=False,
    )
    assert ok.status_code == 302
    assert "/dashboard" in ok.headers["Location"]

    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"Aarav Kulkarni" in dash.data


def test_7_dashboard_without_login_and_8_successful_logout(client):
    """Test 7 & 8: Dashboard requires login, and logout clears session."""
    unauth = client.get("/dashboard", follow_redirects=False)
    assert unauth.status_code == 302
    assert "/login" in unauth.headers["Location"]

    client.post("/register", data=_valid_registration_payload(), follow_redirects=True)
    client.post(
        "/login",
        data={"email": "aarav@engineering.edu", "password": "StrongPass123"},
    )
    assert client.get("/dashboard").status_code == 200

    logout_res = client.post("/logout", follow_redirects=True)
    assert logout_res.status_code == 200
    assert b"logged out securely" in logout_res.data

    after_logout = client.get("/dashboard", follow_redirects=False)
    assert after_logout.status_code == 302
    assert "/login" in after_logout.headers["Location"]


def test_forgot_password_honest_unconfigured_email(client):
    """Verify /forgot-password does not pretend email was sent when SMTP is unconfigured."""
    get_res = client.get("/forgot-password")
    assert get_res.status_code == 200
    assert b"Email Service Not Configured" in get_res.data

    post_res = client.post(
        "/forgot-password",
        data={"email": "aarav@engineering.edu"},
    )
    assert post_res.status_code == 200
    assert b"No outbound email service (SMTP) is configured" in post_res.data


def test_csrf_protection_enforced_when_enabled(tmp_path):
    """Verify Flask-WTF CSRF protection rejects POST requests missing csrf_token."""
    application = create_app("development")
    application.config["SQLALCHEMY_DATABASE_URI"] = (
        f"sqlite:///{(tmp_path / 'csrf.db').as_posix()}"
    )
    application.config["WTF_CSRF_ENABLED"] = True
    with application.app_context():
        db.create_all()

    csrf_client = application.test_client()
    res = csrf_client.post(
        "/login",
        data={"email": "aarav@engineering.edu", "password": "StrongPass123"},
    )
    assert res.status_code == 400
