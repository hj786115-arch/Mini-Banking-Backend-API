import base64
import binascii
import datetime
import hashlib
import hmac
import secrets
from typing import cast

from sqlalchemy.orm import Session

from app.models.otp import OTPDB
from app.models.user import UserDB


# OTP configuration
OTP_EXPIRY_MINUTES = 10
RESEND_COOLDOWN_SECONDS = 60
MAX_OTP_REQUESTS_PER_HOUR = 5
MAX_OTP_ATTEMPTS = 5
OTP_SCRYPT_N = 2**14
OTP_SCRYPT_R = 8
OTP_SCRYPT_P = 1
OTP_SALT_BYTES = 16
OTP_HASH_BYTES = 32


def hash_otp(otp_code: str) -> str:
    """Return a salted scrypt hash suitable for storing an OTP."""
    salt = secrets.token_bytes(OTP_SALT_BYTES)
    digest = hashlib.scrypt(
        otp_code.encode("utf-8"),
        salt=salt,
        n=OTP_SCRYPT_N,
        r=OTP_SCRYPT_R,
        p=OTP_SCRYPT_P,
        dklen=OTP_HASH_BYTES,
    )
    return "scrypt${}${}${}${}${}".format(
        OTP_SCRYPT_N,
        OTP_SCRYPT_R,
        OTP_SCRYPT_P,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_otp_hash(otp_code: str, stored_hash: str) -> bool:
    """Verify an OTP against its salted scrypt hash."""
    try:
        algorithm, n, r, p, salt_value, digest_value = stored_hash.split("$")
        if (
            algorithm != "scrypt"
            or int(n) != OTP_SCRYPT_N
            or int(r) != OTP_SCRYPT_R
            or int(p) != OTP_SCRYPT_P
        ):
            return False

        salt = base64.b64decode(salt_value, validate=True)
        expected_digest = base64.b64decode(digest_value, validate=True)
        if len(salt) != OTP_SALT_BYTES or len(expected_digest) != OTP_HASH_BYTES:
            return False

        actual_digest = hashlib.scrypt(
            otp_code.encode("utf-8"),
            salt=salt,
            n=OTP_SCRYPT_N,
            r=OTP_SCRYPT_R,
            p=OTP_SCRYPT_P,
            dklen=OTP_HASH_BYTES,
        )
    except (ValueError, TypeError, UnicodeEncodeError, binascii.Error):
        return False

    return hmac.compare_digest(actual_digest, expected_digest)


# ==========================================================
# 1. GENERATE A SECURE OTP
# ==========================================================
def generate_otp() -> str:
    """
    Generates a secure 6-digit OTP between 100000 and 999999.
    """
    return str(secrets.randbelow(900000) + 100000)


# ==========================================================
# 2. GENERATE AND SAVE OTP
# ==========================================================
def create_and_save_otp(
    db: Session,
    user: UserDB,
    purpose: str = "signup",
) -> str:
    """
    Generates and saves a new OTP, returning its plaintext value for delivery.
    """

    if purpose not in ("signup", "password_reset"):
        raise ValueError("Invalid OTP purpose")

    # Lock user row to prevent concurrent OTP creation.
    locked_user = cast(
        UserDB | None,
        db.query(UserDB).filter(UserDB.id == user.id).with_for_update().first(),
    )

    if locked_user is None:
        raise ValueError("User not found")

    otp_code = generate_otp()

    # Invalidate only previous OTPs of the same purpose.
    db.query(OTPDB).filter(
        OTPDB.user_id == locked_user.id,
        OTPDB.purpose == purpose,
        OTPDB.is_used.is_(False),
    ).update(
        {"is_used": True},
        synchronize_session=False,
    )

    otp_record = OTPDB(
        user_id=locked_user.id,
        otp_code=hash_otp(otp_code),
        expires_at=(
            datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(minutes=OTP_EXPIRY_MINUTES)
        ),
        is_used=False,
        purpose=purpose,
        attempts=0,
    )

    db.add(otp_record)

    # Execute pending SQL changes before the caller commits and sends email.
    db.flush()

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

    # Lock user row before checking resend limits.
    locked_user = cast(
        UserDB | None,
        db.query(UserDB).filter(UserDB.id == user.id).with_for_update().first(),
    )

    if locked_user is None:
        raise ValueError("User not found")

    if cast(bool, locked_user.is_verified):
        raise ValueError("Account already verified")

    now = datetime.datetime.now(datetime.UTC)
    one_hour_ago = now - datetime.timedelta(hours=1)

    # Count only signup OTP requests.
    recent_otps = cast(
        list[OTPDB],
        db.query(OTPDB)
        .filter(
            OTPDB.user_id == locked_user.id,
            OTPDB.purpose == "signup",
            OTPDB.created_at >= one_hour_ago,
        )
        .order_by(OTPDB.created_at.desc())
        .all(),
    )

    if len(recent_otps) >= MAX_OTP_REQUESTS_PER_HOUR:
        raise ValueError("OTP request limit reached. Please try again after one hour.")

    # Check 60 seconds cooldown.
    if recent_otps:
        latest_otp_time = cast(
            datetime.datetime | None,
            recent_otps[0].created_at,
        )

        if latest_otp_time is not None:
            if latest_otp_time.tzinfo is None:
                latest_otp_time = latest_otp_time.replace(tzinfo=datetime.UTC)

            elapsed = (now - latest_otp_time).total_seconds()

            if elapsed < RESEND_COOLDOWN_SECONDS:
                remaining = int(RESEND_COOLDOWN_SECONDS - elapsed) + 1

                raise ValueError(
                    f"Please wait {remaining} seconds before requesting another OTP."
                )

    return create_and_save_otp(
        db,
        locked_user,
        purpose="signup",
    )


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

    Maximum 5 incorrect attempts are allowed.
    """

    if purpose not in ("signup", "password_reset"):
        return False, "Invalid OTP purpose"

    # Validate OTP format at service level too.
    if (
        not isinstance(entered_otp, str)
        or len(entered_otp) != 6
        or not entered_otp.isdigit()
    ):
        return False, "Invalid OTP"

    # Lock user row to prevent concurrent verification.
    locked_user = cast(
        UserDB | None,
        db.query(UserDB).filter(UserDB.id == user.id).with_for_update().first(),
    )

    if locked_user is None:
        return False, "User not found"

    # Find and lock latest unused OTP of requested purpose.
    otp_record = cast(
        OTPDB | None,
        db.query(OTPDB)
        .filter(
            OTPDB.user_id == locked_user.id,
            OTPDB.purpose == purpose,
            OTPDB.is_used.is_(False),
        )
        .order_by(OTPDB.created_at.desc())
        .with_for_update()
        .first(),
    )

    if otp_record is None:
        return False, "Invalid OTP"

    # Check expiry before comparing OTP.
    expires_at = cast(
        datetime.datetime | None,
        otp_record.expires_at,
    )

    if expires_at is None:
        setattr(otp_record, "is_used", True)
        return False, "OTP expired"

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=datetime.UTC)

    if expires_at <= datetime.datetime.now(datetime.UTC):
        setattr(otp_record, "is_used", True)
        return False, "OTP expired"

    # Check maximum failed attempts.
    current_attempts = cast(int, otp_record.attempts)

    if current_attempts >= MAX_OTP_ATTEMPTS:
        setattr(otp_record, "is_used", True)
        return False, "Maximum OTP attempts reached. Request a new OTP."

    # Secure constant-time OTP comparison.
    stored_otp_hash = str(otp_record.otp_code)

    if not verify_otp_hash(entered_otp, stored_otp_hash):
        new_attempts = current_attempts + 1

        setattr(otp_record, "attempts", new_attempts)

        if new_attempts >= MAX_OTP_ATTEMPTS:
            setattr(otp_record, "is_used", True)

            return (
                False,
                "Maximum OTP attempts reached. Request a new OTP.",
            )

        remaining_attempts = MAX_OTP_ATTEMPTS - new_attempts

        return (
            False,
            f"Invalid OTP. {remaining_attempts} attempts remaining.",
        )

    # Mark OTP as used after successful verification.
    setattr(otp_record, "is_used", True)

    # Only signup OTP verifies the account.
    if purpose == "signup":
        setattr(locked_user, "is_verified", True)

    return True, ""
