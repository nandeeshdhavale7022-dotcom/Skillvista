from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash

from models import db


class Student(db.Model):
    """Represents a registered student user and their academic profile."""

    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(25), nullable=True)
    college_name = db.Column(db.String(200), nullable=True)
    degree = db.Column(db.String(100), nullable=True)
    department = db.Column(db.String(120), nullable=True)
    graduation_year = db.Column(db.Integer, nullable=True)
    password_hash = db.Column(db.String(256), nullable=False)

    # Academic & career preferences
    cgpa = db.Column(db.Float, nullable=True)
    target_role = db.Column(db.String(150), nullable=True)

    # Account preferences & status
    email_notifications = db.Column(db.Boolean, default=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    resumes = db.relationship(
        "Resume", back_populates="student", lazy="dynamic", cascade="all, delete-orphan"
    )
    analysis_results = db.relationship(
        "AnalysisResult",
        back_populates="student",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    recommendations = db.relationship(
        "Recommendation",
        back_populates="student",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    learning_roadmaps = db.relationship(
        "LearningRoadmap",
        back_populates="student",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    @property
    def branch(self) -> str | None:
        """Backward-compatible alias for department."""
        return self.department

    @branch.setter
    def branch(self, value: str | None) -> None:
        self.department = value

    def set_password(self, raw_password: str) -> None:
        """Hash and store the student's password securely."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a candidate password against the stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    def __repr__(self) -> str:
        return f"<Student id={self.id} email={self.email!r}>"
