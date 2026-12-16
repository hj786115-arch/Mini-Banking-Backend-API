import datetime
import jwt

from sqlalchemy.orm import Session
from app.models.otp import OTPDB

from app.models.user import UserDB
from app.models.refresh_token import RefreshTokenDB
from app.models.tenant import TenantDB
from app.schemas.auth import UserRegister

from app.config.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
)

from app.services import otp_service
from app.config.settings import settings


# ==========================================================
# 1. FIND USER BY EMAIL
# ==========================================================
def get_user_by_email(db: Session, email: str) -> UserDB | None:
    """Find a user in the database by email."""

    return db.query(UserDB).filter(UserDB.email == email).first()


# ==========================================================
# 2. REGISTER A NEW USER
# ==========================================================
def register_user(db: Session, user_data: UserRegister) -> UserDB:
    """
    Creates a new user, hashes the password, and generates and sends an OTP.
    """

    # 1. Check whether the email is already registered
    existing_user = get_user_by_email(db, user_data.email)

    if existing_user is not None:
        raise ValueError("Email already registered")

    # 2. Get the default tenant from backend settings
    default_tenant = (
        db.query(TenantDB).filter(TenantDB.id == settings.DEFAULT_TENANT_ID).first()
    )

    if default_tenant is None:
        raise ValueError("Default tenant does not exist")

    # 3. Create a new user object
    new_user = UserDB(
        name=user_data.name,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        role="user",
        tenant_id=default_tenant.id,
        is_verified=False,
    )

    try:
        db.add(new_user)
        db.flush()

        otp_service.create_and_save_otp(db, new_user)

        db.commit()
        db.refresh(new_user)

    except Exception:
        db.rollback()
        raise

    return new_user


# ==========================================================
# 3. VERIFY OTP
# ==========================================================
def verify_user(db: Session, email: str, otp_code: str) -> None:
    """
    Verifies the user's OTP.
    """

    user = get_user_by_email(db, email)

    if user is None:
        raise ValueError("User not found")

    if getattr(user, "is_verified", False) is True:
        raise ValueError("User already verified")

    success, error_message = otp_service.verify_user_otp(db, user, otp_code)

    if not success:
        raise ValueError(error_message)

    try:
        db.commit()

    except Exception:
        db.rollback()
        raise


# ==========================================================
# 4. CREATE AND SAVE TOKEN PAIR
# ==========================================================
def create_user_token_pair(db: Session, user: UserDB) -> dict:
    """
    Generates access and refresh tokens.
    Stores only the refresh token hash in the database.
    """

    token_data = {
        "sub": user.email,
        "role": user.role,
        "tenant_id": user.tenant_id,
    }

    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    now = datetime.datetime.now(datetime.timezone.utc)

    refresh_token_record = RefreshTokenDB(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=now + datetime.timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        is_revoked=False,
    )

    db.add(refresh_token_record)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


# ==========================================================
# 5. LOGIN AND ISSUE TOKEN PAIR
# ==========================================================
def login_user(db: Session, email: str, password: str) -> dict:
    """
    Checks credentials and returns access and refresh tokens.
    """

    user = get_user_by_email(db, email)

    if user is None:
        raise ValueError("Incorrect email or password")

    hashed_password = getattr(user, "hashed_password", None)

    if not hashed_password or not verify_password(password, hashed_password):
        raise ValueError("Incorrect email or password")

    if getattr(user, "is_verified", False) is not True:
        raise ValueError("Please verify your account with OTP first")

    try:
        tokens = create_user_token_pair(db, user)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return tokens


# ==========================================================
# 6. REFRESH ACCESS TOKEN (TOKEN ROTATION)
# ==========================================================
def refresh_user_tokens(db: Session, refresh_token: str) -> dict:
    """
    Validates the refresh token, revokes the old one,
    and issues a new access and refresh token pair.
    """

    # 1. Decode and validate JWT
    try:
        payload = jwt.decode(
            refresh_token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )

        if payload.get("token_type") != "refresh":
            raise ValueError("Invalid refresh token")

        email = payload.get("sub")

        if not isinstance(email, str):
            raise ValueError("Invalid refresh token")

    except jwt.PyJWTError:
        raise ValueError("Invalid or expired refresh token")

    # 2. Find the stored refresh token
    old_token_hash = hash_refresh_token(refresh_token)

    # CHANGED: Lock the database row while rotating the token.
    old_token_record = (
        db.query(RefreshTokenDB)
        .filter(RefreshTokenDB.token_hash == old_token_hash)
        .with_for_update()
        .first()
    )

    if old_token_record is None:
        raise ValueError("Refresh token is invalid or revoked")

    if getattr(old_token_record, "is_revoked", False) is True:
        raise ValueError("Refresh token is invalid or revoked")

    # 3. Check database expiry
    expires_at = getattr(old_token_record, "expires_at", None)

    if not isinstance(expires_at, datetime.datetime):
        raise ValueError("Refresh token has expired")

    # CHANGED: Normalize database datetime to UTC.
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=datetime.UTC)

    if expires_at <= datetime.datetime.now(datetime.UTC):
        raise ValueError("Refresh token has expired")

    # 4. Find the user
    user = get_user_by_email(db, email)

    if user is None:
        raise ValueError("Invalid refresh token")

    record_user_id = getattr(old_token_record, "user_id", None)
    user_id = getattr(user, "id", None)

    if record_user_id != user_id:
        raise ValueError("Invalid refresh token")

    try:
        # 5. Revoke old refresh token
        setattr(old_token_record, "is_revoked", True)

        # 6. Issue new token pair
        tokens = create_user_token_pair(db, user)

        db.commit()

    except Exception:
        db.rollback()
        raise

    return tokens


# ==========================================================
# 7. LOGOUT AND REVOKE REFRESH TOKEN
# ==========================================================
def logout_user(db: Session, refresh_token: str) -> None:
    """
    Revokes the supplied refresh token.
    """

    token_hash = hash_refresh_token(refresh_token)

    token_record = (
        db.query(RefreshTokenDB)
        .filter(RefreshTokenDB.token_hash == token_hash)
        .with_for_update()
        .first()
    )

    # CHANGED: Explicitly check the ORM instance value.
    if token_record is None or getattr(token_record, "is_revoked", False) is True:
        raise ValueError("Refresh token is invalid or already revoked")

    try:
        setattr(token_record, "is_revoked", True)
        db.commit()

    except Exception:
        db.rollback()
        raise


# ==========================================================
# 8. RESEND OTP
# ==========================================================
def resend_user_otp(db: Session, email: str) -> None:
    """
    Finds an unverified user and requests a new OTP.
    Commits the new OTP or rolls back if delivery fails.
    """

    user = get_user_by_email(db, email)

    if user is None:
        raise ValueError("User not found")

    try:
        otp_service.resend_otp(db, user)
        db.commit()

    except Exception:
        db.rollback()
        raise


# ==========================================================
# 9. REQUEST PASSWORD RESET
# ==========================================================
def request_password_reset(db: Session, email: str) -> None:
    """
    Generates and sends a password-reset OTP.
    Uses generic handling to avoid revealing whether an email exists.
    """

    user = get_user_by_email(db, email)

    # Do not reveal whether the email exists or account is verified.
    if user is None or getattr(user, "is_verified", False) is not True:
        return

    try:
        now = datetime.datetime.now(datetime.UTC)
        one_hour_ago = now - datetime.timedelta(hours=1)

        # Count only password-reset OTP requests from the last hour.
        recent_otps = (
            db.query(OTPDB)
            .filter(
                OTPDB.user_id == user.id,
                OTPDB.purpose == "password_reset",
                OTPDB.created_at >= one_hour_ago,
            )
            .order_by(OTPDB.created_at.desc())
            .all()
        )

        if len(recent_otps) >= otp_service.MAX_OTP_REQUESTS_PER_HOUR:
            db.rollback()
            return

        # Enforce resend cooldown.
        if recent_otps:
            latest_otp_time = recent_otps[0].created_at

            if latest_otp_time is not None:
                if latest_otp_time.tzinfo is None:
                    latest_otp_time = latest_otp_time.replace(tzinfo=datetime.UTC)

                elapsed = (now - latest_otp_time).total_seconds()

                if elapsed < otp_service.RESEND_COOLDOWN_SECONDS:
                    db.rollback()
                    return

        # Generate OTP specifically for password reset.
        otp_service.create_and_save_otp(
            db,
            user,
            purpose="password_reset",
        )

        db.commit()

    except Exception:
        db.rollback()

        # ADDED: Log this error securely in production.
        # Do not log OTP codes, passwords, or other secrets.
        return


# ==========================================================
# 10. RESET USER PASSWORD
# ==========================================================
def reset_user_password(
    db: Session,
    email: str,
    otp_code: str,
    new_password: str,
) -> None:
    """
    Verifies password-reset OTP and updates the user's password.
    Revokes all active refresh tokens after successful reset.
    """

    user = get_user_by_email(db, email)

    if user is None or getattr(user, "is_verified", False) is not True:
        raise ValueError("Invalid email or OTP")

    try:
        # Verify only password-reset OTPs.
        success, error_message = otp_service.verify_user_otp(
            db,
            user,
            otp_code,
            purpose="password_reset",
        )

        if not success:
            raise ValueError("Invalid email or OTP")

        # Hash the new password before saving.
        setattr(user, "hashed_password", get_password_hash(new_password))

        # Revoke all active refresh tokens for this user.
        db.query(RefreshTokenDB).filter(
            RefreshTokenDB.user_id == user.id,
            RefreshTokenDB.is_revoked.is_(False),
        ).update(
            {"is_revoked": True},
            synchronize_session=False,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise
