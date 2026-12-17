from datetime import datetime, timezone

from models import db


class AnalysisResult(db.Model):
    """Stores resume quality, extracted skills, and skill gap analysis outcomes."""

    __tablename__ = "analysis_results"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id = db.Column(
        db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=True, index=True
    )
    job_role_id = db.Column(
        db.Integer, db.ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True, index=True
    )

    readiness_score = db.Column(db.Float, nullable=True)
    quality_score = db.Column(db.Float, nullable=True)
    extracted_skills_json = db.Column(db.Text, nullable=True)
    missing_sections_json = db.Column(db.Text, nullable=True)
    analysis_details_json = db.Column(db.Text, nullable=True)
    matched_skills_json = db.Column(db.Text, nullable=True)
    missing_skills_json = db.Column(db.Text, nullable=True)
    summary_notes = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(30), nullable=False, default="pending")

    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    student = db.relationship("Student", back_populates="analysis_results")
    resume = db.relationship("Resume", back_populates="analysis_results")
    job_role = db.relationship("JobRole", back_populates="analysis_results")
    recommendations = db.relationship(
        "Recommendation", back_populates="analysis_result", lazy="dynamic"
    )
    learning_roadmaps = db.relationship(
        "LearningRoadmap", back_populates="analysis_result", lazy="dynamic"
    )

    def __repr__(self) -> str:
        return f"<AnalysisResult id={self.id} student_id={self.student_id} status={self.status!r}>"
