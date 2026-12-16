from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base


class OTPDB(Base):
    __tablename__ = "otps"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    otp_code = Column(String, nullable=False)

    # CHANGED: timezone-aware UTC datetime
    expires_at = Column(DateTime(timezone=True), nullable=False)

    is_used = Column(Boolean, default=False)

    # CHANGED: timezone-aware UTC timestamp
    created_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # ADDED: OTP purpose distinguishes signup and password reset
    purpose = Column(
        String(30),
        nullable=False,
        default="signup",
    )

    user = relationship("UserDB")
