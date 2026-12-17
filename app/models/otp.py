from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    ForeignKey,
    DateTime,
    Index,
    text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class OTPDB(Base):
    __tablename__ = "otps"

    # ADDED: Index for faster OTP lookup and verification.
    __table_args__ = (
        Index(
            "ix_otps_user_purpose_used_created",
            "user_id",
            "purpose",
            "is_used",
            "created_at",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    otp_code = Column(String(255), nullable=False)

    # CHANGED: Timezone-aware UTC datetime.
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )

    # CHANGED: Explicit database and Python defaults.
    is_used = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    # CHANGED: Timezone-aware UTC timestamp.
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("CURRENT_TIMESTAMP"),
    )

    # ADDED: OTP purpose distinguishes signup and password reset.
    purpose = Column(
        String(30),
        nullable=False,
        default="signup",
        server_default=text("'signup'"),
    )

    # ADDED: Track failed OTP verification attempts.
    attempts = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    user = relationship("UserDB")
