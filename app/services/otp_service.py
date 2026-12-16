import datetime
import secrets
from typing import cast

from sqlalchemy.orm import Session

from app.models.otp import OTPDB
from app.models.user import UserDB
from app.services.email_service import send_otp_email


# OTP configuration
OTP_EXPIRY_MINUTES = 10
RESEND_COOLDOWN_SECONDS = 60
MAX_OTP_REQUESTS_PER_HOUR = 5


# ==========================================================
# 1. GENERATE A SECURE OTP
# ==========================================================
def generate_otp() -> str:
    """
    Generates a secure 6-digit OTP between 100000 and 999999.
    """
    return str(secrets.randbelow(900000) + 100000)


# ==========================================================
# 2. GENERATE, SAVE, AND SEND OTP
# ==========================================================
def create_and_save_otp(
    db: Session,
    user: UserDB,
    purpose: str = "signup",
) -> str:
    """
    Generates a new OTP, saves it in OTPDB,
    and sends it through email_service.
    """

    if purpose not in ("signup", "password_reset"):
        raise ValueError("Invalid OTP purpose")

    otp_code = generate_otp()

    # Invalidate only previous OTPs of the same purpose
    db.query(OTPDB).filter(
        OTPDB.user_id == user.id,
        OTPDB.purpose == purpose,
        OTPDB.is_used.is_(False),
    ).update(
        {"is_used": True},
        synchronize_session=False,
    )

    otp_record = OTPDB(
        user_id=user.id,
        otp_code=otp_code,
        expires_at=(
            datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(minutes=OTP_EXPIRY_MINUTES)
        ),
        is_used=False,
        purpose=purpose,
    )

    db.add(otp_record)

    # Keep legacy user OTP field for signup only
    if purpose == "signup":
        setattr(user, "otp_code", otp_code)

    # CHANGED: Pass purpose to email service
    email_sent = send_otp_email(
        cast(str, user.email),
        otp_code,
        purpose=purpose,
    )

    if not email_sent:
        raise RuntimeError("OTP email delivery failed. Please try again.")

    return otp_code


# ==========================================================
# 3. RESEND SIGNUP OTP WITH COOLDOWN AND HOURLY LIMIT
# ==========================================================
def resend_otp(db: Session, user: UserDB) -> str:
    """
    Resends signup OTP for an unverified user.

    Rules:
    - 60 seconds cooldown
    - Maximum 5 OTP requests per hour
    """

    if cast(bool, user.is_verified):
        raise ValueError("Account already verified")

    now = datetime.datetime.now(datetime.UTC)
    one_hour_ago = now - datetime.timedelta(hours=1)

    # Count only signup OTP requests
    recent_otps = (
        db.query(OTPDB)
        .filter(
            OTPDB.user_id == user.id,
            OTPDB.purpose == "signup",
            OTPDB.created_at >= one_hour_ago,
        )
        .order_by(OTPDB.created_at.desc())
        .all()
    )

    if len(recent_otps) >= MAX_OTP_REQUESTS_PER_HOUR:
        raise ValueError("OTP request limit reached. Please try again after one hour.")

    # Check 60 seconds cooldown
    if recent_otps:
        latest_otp_time = recent_otps[0].created_at

        if latest_otp_time is not None:
            if latest_otp_time.tzinfo is None:
                latest_otp_time = latest_otp_time.replace(tzinfo=datetime.UTC)

            elapsed = (now - latest_otp_time).total_seconds()

            if elapsed < RESEND_COOLDOWN_SECONDS:
                remaining = int(RESEND_COOLDOWN_SECONDS - elapsed) + 1

                raise ValueError(
                    f"Please wait {remaining} seconds before requesting another OTP."
                )

    return create_and_save_otp(db, user, purpose="signup")


# ==========================================================
# 4. VERIFY OTP
# ==========================================================
def verify_user_otp(
    db: Session,
    user: UserDB,
    entered_otp: str,
    purpose: str = "signup",
) -> tuple[bool, str]:
    """
    Verifies OTP according to its purpose.
    """

    if purpose not in ("signup", "password_reset"):
        return False, "Invalid OTP purpose"

    # Find latest unused OTP of requested purpose
    otp_record = (
        db.query(OTPDB)
        .filter(
            OTPDB.user_id == user.id,
            OTPDB.purpose == purpose,
            OTPDB.is_used.is_(False),
        )
        .order_by(OTPDB.created_at.desc())
        .first()
    )

    if otp_record is None:
        return False, "Invalid OTP"

    # Compare entered OTP
    if str(otp_record.otp_code) != entered_otp:
        return False, "Invalid OTP"

    # Check expiry
    expires_at = cast(datetime.datetime | None, otp_record.expires_at)

    if expires_at is None:
        return False, "OTP expired"

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=datetime.UTC)

    if expires_at <= datetime.datetime.now(datetime.UTC):
        return False, "OTP expired"

    # Mark OTP as used
    setattr(otp_record, "is_used", True)

    # Only signup OTP verifies the account
    if purpose == "signup":
        setattr(user, "is_verified", True)
        setattr(user, "otp_code", None)

    return True, ""
