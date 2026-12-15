import datetime
import secrets
from typing import cast

from sqlalchemy.orm import Session

from app.models.otp import OTPDB
from app.models.user import UserDB
from app.services.email_service import send_otp_email


# ==========================================================
# 1. SECURE OTP GENERATE KARNA
# ==========================================================
def generate_otp() -> str:
    """
    6-digit ka secure OTP banata hai (100000 se 999999 ke darmiyan).
    secrets module use kiya gaya hai taake prediction mushkil ho.
    """
    return str(secrets.randbelow(900000) + 100000)


# ==========================================================
# 2. OTP BANANA, DB MEIN SAVE KARNA AUR EMAIL/CONSOLE PAR BHEJNA
# ==========================================================
def create_and_save_otp(db: Session, user: UserDB) -> str:
    """
    Naya OTP banata hai, OTPDB table mein save karta hai,
    aur email_service ke zariye bhejta hai (console ya smtp mode ke hisaab se).
    """
    otp_code = generate_otp()

    # Purane unused OTPs ko used mark kar do (taake ek waqt mein ek hi valid OTP ho)
    db.query(OTPDB).filter(OTPDB.user_id == user.id, OTPDB.is_used.is_(False)).update(
        {"is_used": True}
    )

    # Naya OTP record banao (10 minute expiry ke sath)
    otp_record = OTPDB(
        user_id=user.id,
        otp_code=otp_code,
        expires_at=datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=10),
        is_used=False,
    )
    db.add(otp_record)

    # User ke record mein bhi latest OTP code save kar do (agar aap ka UserDB isko use karta hai)
    setattr(user, "otp_code", otp_code)

    # OTP ko email/console par bhejo
    send_otp_email(cast(str, user.email), otp_code)

    return otp_code


# ==========================================================
# 3. OTP VERIFY KARNA
# ==========================================================
def verify_user_otp(db: Session, user: UserDB, entered_otp: str) -> tuple[bool, str]:
    """
    User ke bheje gaye OTP ko verify karta hai.
    Returns: (success: bool, error_message: str)
    """
    # 1. Latest unused OTP record dhundo
    otp_record = (
        db.query(OTPDB)
        .filter(OTPDB.user_id == user.id, OTPDB.is_used.is_(False))
        .order_by(OTPDB.created_at.desc())
        .first()
    )

    if otp_record is None:
        return False, "Invalid OTP"

    # 2. Entered OTP aur DB OTP compare karo
    if str(otp_record.otp_code) != entered_otp:
        return False, "Invalid OTP"

    # 3. Expiry check karo
    expires_at = cast(datetime.datetime | None, otp_record.expires_at)
    if expires_at is None:
        return False, "OTP expired"

    # Agar purana naive timestamp ho to UTC assume karo
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=datetime.UTC)

    if expires_at < datetime.datetime.now(datetime.UTC):
        return False, "OTP expired"

    # 4. Sab sahi hai -> OTP ko used mark karo aur user ko verified karo
    setattr(otp_record, "is_used", True)
    setattr(user, "is_verified", True)
    setattr(user, "otp_code", None)

    return True, ""
