from datetime import datetime, timezone

from models import db


class DatasetColumnMapping(db.Model):
    """Stores configurable column mappings for an uploaded CSV dataset."""

    __tablename__ = "dataset_column_mappings"

    id = db.Column(db.Integer, primary_key=True)
    dataset_file_id = db.Column(
        db.Integer,
        db.ForeignKey("dataset_files.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    job_role_col = db.Column(db.String(150), nullable=True)
    required_technical_skills_col = db.Column(db.String(150), nullable=True)
    preferred_skills_col = db.Column(db.String(150), nullable=True)
    soft_skills_col = db.Column(db.String(150), nullable=True)
    experience_level_col = db.Column(db.String(150), nullable=True)
    job_description_col = db.Column(db.String(150), nullable=True)

    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    dataset_file = db.relationship("DatasetFile", back_populates="column_mapping")

    def to_dict(self) -> dict[str, str | None]:
        """Serialize column mappings as a clean dictionary."""
        return {
            "job_role_col": self.job_role_col,
            "required_technical_skills_col": self.required_technical_skills_col,
            "preferred_skills_col": self.preferred_skills_col,
            "soft_skills_col": self.soft_skills_col,
            "experience_level_col": self.experience_level_col,
            "job_description_col": self.job_description_col,
        }
