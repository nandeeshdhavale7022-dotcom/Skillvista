from datetime import datetime, timezone

from models import db


class DatasetFile(db.Model):
    """Stores metadata for administrator-uploaded placement CSV datasets."""

    __tablename__ = "dataset_files"

    id = db.Column(db.Integer, primary_key=True)
    uploaded_by_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="SET NULL"), nullable=True
    )

    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_path = db.Column(db.String(500), nullable=False)
    cleaned_file_path = db.Column(db.String(500), nullable=True)
    file_size_bytes = db.Column(db.Integer, nullable=False, default=0)

    row_count = db.Column(db.Integer, nullable=False, default=0)
    column_count = db.Column(db.Integer, nullable=False, default=0)
    columns_json = db.Column(db.Text, nullable=True)

    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    upload_status = db.Column(db.String(30), nullable=False, default="uploaded")
    uploaded_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    uploaded_by = db.relationship("Student")
    column_mapping = db.relationship(
        "DatasetColumnMapping",
        back_populates="dataset_file",
        uselist=False,
        cascade="all, delete-orphan",
    )
    analysis_record = db.relationship(
        "DatasetAnalysis",
        back_populates="dataset_file",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<DatasetFile id={self.id} filename={self.original_filename!r} active={self.is_active}>"
