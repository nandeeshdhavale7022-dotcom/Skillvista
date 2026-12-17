from datetime import datetime, timezone

from models import db


class Resume(db.Model):
    """Stores metadata, extracted text, skills, and quality assessment for uploaded resumes."""

    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )

    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)

    # Stage 5 extracted text & analysis storage
    extracted_text = db.Column(db.Text, nullable=True)
    parsed_skills_json = db.Column(db.Text, nullable=True)
    extracted_info_json = db.Column(db.Text, nullable=True)
    quality_score = db.Column(db.Float, nullable=True)
    missing_sections_json = db.Column(db.Text, nullable=True)
    analysis_results_json = db.Column(db.Text, nullable=True)
    parse_status = db.Column(db.String(30), nullable=False, default="pending")
    parse_error = db.Column(db.Text, nullable=True)

    uploaded_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    student = db.relationship("Student", back_populates="resumes")
    analysis_results = db.relationship(
        "AnalysisResult",
        back_populates="resume",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Resume id={self.id} filename={self.original_filename!r} status={self.parse_status!r}>"
