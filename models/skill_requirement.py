from datetime import datetime, timezone

from models import db


class SkillRequirement(db.Model):
    """Stores an individual technical or soft skill requirement for a JobRole."""

    __tablename__ = "skill_requirements"

    id = db.Column(db.Integer, primary_key=True)
    job_role_id = db.Column(
        db.Integer, db.ForeignKey("job_roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    skill_name = db.Column(db.String(120), nullable=False)
    normalized_name = db.Column(db.String(120), nullable=False, index=True)
    skill_category = db.Column(db.String(30), nullable=False, default="technical")
    requirement_level = db.Column(db.String(30), nullable=False, default="required")
    weight = db.Column(db.Float, nullable=False, default=1.0)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    job_role = db.relationship("JobRole", back_populates="skill_requirements")

    def __repr__(self) -> str:
        return (
            f"<SkillRequirement role_id={self.job_role_id} "
            f"skill={self.skill_name!r} level={self.requirement_level!r}>"
        )
