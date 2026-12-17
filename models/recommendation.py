from datetime import datetime, timezone

from models import db


class Recommendation(db.Model):
    """Stores AI-generated career and role recommendations for a student."""

    __tablename__ = "recommendations"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_role_id = db.Column(
        db.Integer, db.ForeignKey("job_roles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    analysis_result_id = db.Column(
        db.Integer,
        db.ForeignKey("analysis_results.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    recommended_role_title = db.Column(db.String(150), nullable=False)
    match_score = db.Column(db.Float, nullable=True)
    rationale = db.Column(db.Text, nullable=True)
    priority_rank = db.Column(db.Integer, nullable=True)

    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    student = db.relationship("Student", back_populates="recommendations")
    job_role = db.relationship("JobRole", back_populates="recommendations")
    analysis_result = db.relationship("AnalysisResult", back_populates="recommendations")

    def __repr__(self) -> str:
        return (
            f"<Recommendation id={self.id} role={self.recommended_role_title!r} "
            f"student_id={self.student_id}>"
        )
