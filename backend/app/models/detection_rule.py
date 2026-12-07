from sqlalchemy import Boolean, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.models.base import Base, TimestampMixin


class DetectionRuleRecord(TimestampMixin, Base):
    """A custom Gitleaks rule added by an admin (#136)."""

    __tablename__ = "detection_rules"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    regex: Mapped[str] = mapped_column(Text, nullable=False)
    # Comma-separated, lowercase; Gitleaks only applies the regex to text containing one.
    keywords: Mapped[str] = mapped_column(Text, nullable=False, default="")
    entropy: Mapped[float | None] = mapped_column(Float)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
