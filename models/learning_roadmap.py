from datetime import datetime, timezone

from models import db


class LearningRoadmap(db.Model):
    """Stores structured learning milestones tailored to bridge skill gaps."""

    __tablename__ = "learning_roadmaps"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    analysis_result_id = db.Column(
        db.Integer,
        db.ForeignKey("analysis_results.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    skill_name = db.Column(db.String(120), nullable=False)
    milestone_title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    resource_type = db.Column(db.String(60), nullable=True)
    resource_url = db.Column(db.String(500), nullable=True)
    phase_order = db.Column(db.Integer, nullable=False, default=1)
    estimated_hours = db.Column(db.Float, nullable=True)
    completion_status = db.Column(db.String(30), nullable=False, default="not_started")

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
    student = db.relationship("Student", back_populates="learning_roadmaps")
    analysis_result = db.relationship("AnalysisResult", back_populates="learning_roadmaps")

    def __repr__(self) -> str:
        return f"<LearningRoadmap id={self.id} skill={self.skill_name!r} status={self.completion_status!r}>"
