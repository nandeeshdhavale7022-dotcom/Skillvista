from datetime import datetime, timezone

from models import db


class JobRole(db.Model):
    """Represents a target job role for placement skill gap evaluation."""

    __tablename__ = "job_roles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), unique=True, nullable=False, index=True)
    category = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    experience_level = db.Column(db.String(80), nullable=True)

    # Flexible JSON columns and normalized SkillRequirement relation
    required_skills_json = db.Column(db.Text, nullable=True)
    preferred_skills_json = db.Column(db.Text, nullable=True)
    soft_skills_json = db.Column(db.Text, nullable=True)
    source = db.Column(db.String(120), nullable=True)
    is_sample = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    skill_requirements = db.relationship(
        "SkillRequirement",
        back_populates="job_role",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    skill_gap_analyses = db.relationship(
        "SkillGapAnalysis",
        back_populates="job_role",
        lazy="dynamic",
    )
    analysis_results = db.relationship(
        "AnalysisResult", back_populates="job_role", lazy="dynamic"
    )
    recommendations = db.relationship(
        "Recommendation", back_populates="job_role", lazy="dynamic"
    )

    def __repr__(self) -> str:
        return f"<JobRole id={self.id} title={self.title!r}>"
