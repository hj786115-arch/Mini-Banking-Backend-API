from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)

from app.db.base import Base


class EmailOutboxDB(Base):
    __tablename__ = "email_outbox"

    __table_args__ = (
        CheckConstraint(
            "purpose IN ('signup', 'password_reset')",
            name="ck_email_outbox_purpose",
        ),
        CheckConstraint(
            "status IN ('pending', 'sent', 'failed')",
            name="ck_email_outbox_status",
        ),
        Index(
            "ix_email_outbox_pending",
            "status",
            "next_attempt_at",
        ),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    receiver_email = Column(String(255), nullable=False)
    purpose = Column(String(32), nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    last_error_type = Column(String(100), nullable=True)
    next_attempt_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
