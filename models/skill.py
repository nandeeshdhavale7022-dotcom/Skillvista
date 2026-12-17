from datetime import datetime, timezone

from models import db


class Skill(db.Model):
    """Represents a normalized skill entry populated from future datasets or parsing."""

    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    normalized_name = db.Column(db.String(120), nullable=False, index=True)
    category = db.Column(db.String(100), nullable=True)
    description = db.Column(db.Text, nullable=True)
    source = db.Column(db.String(100), nullable=True)

    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def __repr__(self) -> str:
        return f"<Skill id={self.id} name={self.name!r}>"
