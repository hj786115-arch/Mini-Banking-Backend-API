from sqlalchemy import Column, DateTime, Index, Integer, String, text

from app.db.base import Base


class LoginAttemptDB(Base):
    __tablename__ = "login_attempts"

    __table_args__ = (
        Index("ix_login_attempts_updated_at", "updated_at"),
    )

    key_hash = Column(String(64), primary_key=True)
    failed_attempts = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    window_started_at = Column(DateTime(timezone=True), nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )
