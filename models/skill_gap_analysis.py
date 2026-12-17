from datetime import datetime, timezone

from models import db


class SkillGapAnalysis(db.Model):
    """Stores a student's complete skill gap analysis against a target JobRole."""

    __tablename__ = "skill_gap_analyses"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resume_id = db.Column(
        db.Integer, db.ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_role_id = db.Column(
        db.Integer, db.ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_role_title = db.Column(db.String(150), nullable=False)

    matched_skills_json = db.Column(db.Text, nullable=True)
    partially_matched_skills_json = db.Column(db.Text, nullable=True)
    missing_skills_json = db.Column(db.Text, nullable=True)
    preferred_matches_json = db.Column(db.Text, nullable=True)
    soft_skill_comparison_json = db.Column(db.Text, nullable=True)
    suggested_skills_json = db.Column(db.Text, nullable=True)

    total_required_count = db.Column(db.Integer, nullable=False, default=0)
    matched_count = db.Column(db.Integer, nullable=False, default=0)
    partial_count = db.Column(db.Integer, nullable=False, default=0)
    missing_count = db.Column(db.Integer, nullable=False, default=0)

    skill_gap_percentage = db.Column(db.Float, nullable=True)
    readiness_score = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(30), nullable=False, default="completed")
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    student = db.relationship("Student")
    resume = db.relationship("Resume")
    job_role = db.relationship("JobRole", back_populates="skill_gap_analyses")
    match_results = db.relationship(
        "SkillMatchResult",
        back_populates="analysis",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return (
            f"<SkillGapAnalysis id={self.id} student_id={self.student_id} "
            f"role={self.job_role_title!r} readiness={self.readiness_score}>"
        )
