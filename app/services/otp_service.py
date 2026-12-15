import datetime
import secrets
from typing import cast

from sqlalchemy.orm import Session

from app.models.otp import OTPDB
from app.models.user import UserDB
from app.services.email_service import send_otp_email


# ==========================================================
# 1. GENERATE A SECURE OTP
# ==========================================================
def generate_otp() -> str:
    """
    Generates a secure 6-digit OTP between 100000 and 999999.
    Uses the secrets module to make the value difficult to predict.
    """
    return str(secrets.randbelow(900000) + 100000)


# ==========================================================
# 2. GENERATE, SAVE, AND SEND OTP BY EMAIL OR CONSOLE
# ==========================================================
def create_and_save_otp(db: Session, user: UserDB) -> str:
    """
    Generates a new OTP, saves it in the OTPDB table,
    and sends it through email_service in console or SMTP mode.
    """
    otp_code = generate_otp()

    # Mark older unused OTPs as used so only one OTP remains valid at a time
    db.query(OTPDB).filter(OTPDB.user_id == user.id, OTPDB.is_used.is_(False)).update(
        {"is_used": True}
    )

    # Create a new OTP record with a 10-minute expiry
    otp_record = OTPDB(
        user_id=user.id,
        otp_code=otp_code,
        expires_at=datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=10),
        is_used=False,
    )
    db.add(otp_record)

    # Save the latest OTP code on the user record if UserDB uses this field
    setattr(user, "otp_code", otp_code)

    # Send the OTP by email or print it to the console
    send_otp_email(cast(str, user.email), otp_code)

    return otp_code


# ==========================================================
# 3. VERIFY OTP
# ==========================================================
def verify_user_otp(db: Session, user: UserDB, entered_otp: str) -> tuple[bool, str]:
    """
    Verifies the OTP entered by the user.
    Returns: (success: bool, error_message: str)
    """
    # 1. Find the latest unused OTP record
    otp_record = (
        db.query(OTPDB)
        .filter(OTPDB.user_id == user.id, OTPDB.is_used.is_(False))
        .order_by(OTPDB.created_at.desc())
        .first()
    )

    if otp_record is None:
        return False, "Invalid OTP"

    # 2. Compare the entered OTP with the database OTP
    if str(otp_record.otp_code) != entered_otp:
        return False, "Invalid OTP"

    # 3. Check for expiry
    expires_at = cast(datetime.datetime | None, otp_record.expires_at)
    if expires_at is None:
        return False, "OTP expired"

    # Assume UTC if the timestamp is a legacy naive datetime
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=datetime.UTC)

    if expires_at < datetime.datetime.now(datetime.UTC):
        return False, "OTP expired"

    # 4. If valid, mark the OTP as used and verify the user
    setattr(otp_record, "is_used", True)
    setattr(user, "is_verified", True)
    setattr(user, "otp_code", None)

    return True, ""
