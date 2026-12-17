from datetime import datetime, timezone

from models import db


class SkillMatchResult(db.Model):
    """Stores per-skill match details (matched, partially_matched, or missing) for an analysis."""

    __tablename__ = "skill_match_results"

    id = db.Column(db.Integer, primary_key=True)
    analysis_id = db.Column(
        db.Integer,
        db.ForeignKey("skill_gap_analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )

    required_skill_name = db.Column(db.String(120), nullable=False)
    skill_category = db.Column(db.String(30), nullable=False, default="technical")
    requirement_level = db.Column(db.String(30), nullable=False, default="required")
    match_status = db.Column(db.String(30), nullable=False)  # matched | partially_matched | missing
    matched_resume_skill = db.Column(db.String(120), nullable=True)
    match_method = db.Column(db.String(30), nullable=False, default="none")  # exact | alias | semantic | none
    similarity_score = db.Column(db.Float, nullable=True)
    reason = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    analysis = db.relationship("SkillGapAnalysis", back_populates="match_results")

    def __repr__(self) -> str:
        return (
            f"<SkillMatchResult analysis_id={self.analysis_id} "
            f"skill={self.required_skill_name!r} status={self.match_status!r}>"
        )
