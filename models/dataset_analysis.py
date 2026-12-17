from datetime import datetime, timezone

from models import db


class DatasetAnalysis(db.Model):
    """Caches aggregated Pandas/NumPy analytics metadata for an uploaded dataset."""

    __tablename__ = "dataset_analyses"

    id = db.Column(db.Integer, primary_key=True)
    dataset_file_id = db.Column(
        db.Integer,
        db.ForeignKey("dataset_files.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    unique_job_roles_count = db.Column(db.Integer, nullable=False, default=0)
    unique_technical_skills_count = db.Column(db.Integer, nullable=False, default=0)
    unique_soft_skills_count = db.Column(db.Integer, nullable=False, default=0)
    total_missing_values = db.Column(db.Integer, nullable=False, default=0)
    duplicate_rows_count = db.Column(db.Integer, nullable=False, default=0)

    overview_json = db.Column(db.Text, nullable=True)
    skill_analytics_json = db.Column(db.Text, nullable=True)
    role_analytics_json = db.Column(db.Text, nullable=True)
    data_quality_json = db.Column(db.Text, nullable=True)

    analyzed_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    dataset_file = db.relationship("DatasetFile", back_populates="analysis_record")
