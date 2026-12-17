import datetime
import logging
import jwt
import uuid

from typing import Any, cast

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.otp import OTPDB
from app.models.user import UserDB
from app.models.refresh_token import RefreshTokenDB
from app.models.tenant import TenantDB
from app.models.branch import BranchDB

from app.schemas.auth import UserRegister

from app.config.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
)

from app.services import otp_service
from app.services.email_service import (
    queue_otp_email_retry,
    send_otp_email,
)
from app.services.login_rate_limit import (
    LoginRateLimitExceeded,
    check_login_rate_limit,
    clear_email_login_failures,
    record_login_failure,
)
from app.config.settings import settings


logger = logging.getLogger(__name__)


class OtpEmailDeliveryPending(Exception):
    """Raised when an OTP email is durably queued for retry."""


# ==========================================================
# 1. FIND USER BY EMAIL
# ==========================================================
def get_user_by_email(db: Session, email: str) -> UserDB | None:
    """Find a user in the database by email."""

    return cast(
        UserDB | None,
        db.query(UserDB).filter(UserDB.email == email).first(),
    )


# ==========================================================
# 2. REGISTER A NEW USER
# ==========================================================
def register_user(db: Session, user_data: UserRegister) -> UserDB:
    """
    Creates a new user, validates the selected branch,
    hashes the password, and generates and sends an OTP.
    """

    existing_user = get_user_by_email(db, user_data.email)

    if existing_user is not None:
        raise ValueError("Email already registered")

    default_tenant = cast(
        TenantDB | None,
        db.query(TenantDB).filter(TenantDB.id == settings.DEFAULT_TENANT_ID).first(),
    )

    if default_tenant is None:
        raise ValueError("Default tenant does not exist")

    requested_branch_id = user_data.branch_id

    if requested_branch_id is None:
        selected_branch = cast(
            BranchDB | None,
            db.query(BranchDB)
            .filter(
                BranchDB.tenant_id == default_tenant.id,
                BranchDB.code == "MB-01",
            )
            .first(),
        )

    else:
        selected_branch = cast(
            BranchDB | None,
            db.query(BranchDB)
            .filter(
                BranchDB.id == requested_branch_id,
                BranchDB.tenant_id == default_tenant.id,
            )
            .first(),
        )

    if selected_branch is None:
        raise ValueError(
            "Selected branch does not exist or does not belong to this bank"
        )

    new_user = UserDB(
        name=user_data.name,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        role="user",
        tenant_id=default_tenant.id,
        branch_id=selected_branch.id,
        is_verified=False,
    )

    otp_code = ""
    try:
        db.add(new_user)
        db.flush()

        otp_code = otp_service.create_and_save_otp(
            db,
            new_user,
            purpose="signup",
        )

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        existing_user = get_user_by_email(db, user_data.email)

        if existing_user is not None:
            raise ValueError("Email already registered") from exc

        logger.exception("Database integrity error during registration")

        raise RuntimeError(
            "Registration could not be completed. Please try again."
        ) from exc

    except Exception:
        db.rollback()
        raise

    if not send_otp_email(
        user_data.email,
        otp_code,
        purpose="signup",
    ):
        logger.error("Signup OTP email delivery failed after database commit")
        queue_otp_email_retry(
            db,
            cast(int, new_user.id),
            user_data.email,
            "signup",
        )
        db.commit()
        raise OtpEmailDeliveryPending(
            "Account created. OTP email delivery is queued for retry; "
            "wait for the email before entering a code."
        )

    db.refresh(new_user)
    return new_user


# ==========================================================
# 3. VERIFY OTP
# ==========================================================
def verify_user(db: Session, email: str, otp_code: str) -> None:
    """
    Verifies the user's signup OTP.

    Failed OTP attempts are committed so that the
    maximum-attempt security limit cannot be bypassed.
    """

    try:
        user = get_user_by_email(db, email)

        if user is None:
            raise ValueError("User not found")

        if cast(bool, user.is_verified):
            raise ValueError("User already verified")

        success, error_message = otp_service.verify_user_otp(
            db,
            user,
            otp_code,
            purpose="signup",
        )

        if not success:
            db.commit()
            raise ValueError(error_message)

        db.commit()

    except ValueError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# ==========================================================
# 4. CREATE AND SAVE TOKEN PAIR
# ==========================================================
def create_user_token_pair(
    db: Session,
    user: UserDB,
    session_id: str | None = None,
) -> dict[str, str]:
    """
    Generates access and refresh tokens.
    Stores only the refresh token hash in the database.
    """

    session_id = session_id or str(uuid.uuid4())
    token_data: dict[str, Any] = {
        "sub": user.email,
        "role": user.role,
        "tenant_id": user.tenant_id,
        "branch_id": user.branch_id,
        "sid": session_id,
    }

    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    now = datetime.datetime.now(datetime.timezone.utc)

    refresh_token_record = RefreshTokenDB(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        session_id=session_id,
        expires_at=(now + datetime.timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)),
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
def login_user(
    db: Session,
    email: str,
    password: str,
    client_ip: str | None = None,
) -> dict[str, str]:
    """
    Checks credentials and returns access and refresh tokens.
    """

    retry_after = check_login_rate_limit(db, email, client_ip)
    if retry_after is not None:
        db.rollback()
        raise LoginRateLimitExceeded(retry_after)

    user = get_user_by_email(db, email)

    hashed_password = (
        cast(str | None, getattr(user, "hashed_password", None))
        if user is not None
        else None
    )

    if (
        user is None
        or not hashed_password
        or not verify_password(password, hashed_password)
    ):
        try:
            record_login_failure(db, email, client_ip)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Failed to record unsuccessful login attempt")
            raise RuntimeError("Unable to process login request") from None
        raise ValueError("Incorrect email or password")

    if not cast(bool, user.is_verified):
        db.rollback()
        raise ValueError("Please verify your account with OTP first")

    try:
        tokens = create_user_token_pair(db, user)
        clear_email_login_failures(db, email)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return tokens


# ==========================================================
# 6. REFRESH ACCESS TOKEN (TOKEN ROTATION)
# ==========================================================
def refresh_user_tokens(
    db: Session,
    refresh_token: str,
) -> dict[str, str]:
    """
    Validates the refresh token, revokes the old one,
    and issues a new access and refresh token pair.
    """

    try:
        payload = jwt.decode(
            refresh_token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )

        if payload.get("token_type") != "refresh":
            raise ValueError("Invalid refresh token")

        session_id = payload.get("sid")
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("Invalid refresh token")

        email = payload.get("sub")

        if not isinstance(email, str) or not email.strip():
            raise ValueError("Invalid refresh token")

    except jwt.PyJWTError as exc:
        raise ValueError("Invalid or expired refresh token") from exc

    try:
        old_token_hash = hash_refresh_token(refresh_token)

        old_token_record = cast(
            RefreshTokenDB | None,
            db.query(RefreshTokenDB)
            .filter(RefreshTokenDB.token_hash == old_token_hash)
            .with_for_update()
            .first(),
        )

        if old_token_record is None:
            raise ValueError("Refresh token is invalid or revoked")

        if cast(bool, old_token_record.is_revoked):
            raise ValueError("Refresh token is invalid or revoked")

        if getattr(old_token_record, "session_id") != session_id:
            raise ValueError("Invalid refresh token")

        expires_at = cast(
            datetime.datetime | None,
            old_token_record.expires_at,
        )

        if expires_at is None:
            raise ValueError("Refresh token has expired")

        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=datetime.timezone.utc)

        if expires_at <= datetime.datetime.now(datetime.timezone.utc):
            raise ValueError("Refresh token has expired")

        user = get_user_by_email(db, email)

        if user is None:
            raise ValueError("Invalid refresh token")

        if cast(int, getattr(old_token_record, "user_id")) != cast(
            int,
            getattr(user, "id"),
        ):
            raise ValueError("Invalid refresh token")

        if not cast(bool, user.is_verified):
            raise ValueError("User account is not verified")

        setattr(old_token_record, "is_revoked", True)

        tokens = create_user_token_pair(db, user, session_id=session_id)

        db.commit()

        return tokens

    except ValueError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        logger.exception("Refresh token rotation failed")
        raise RuntimeError("Unable to refresh session") from None


# ==========================================================
# 7. LOGOUT AND REVOKE REFRESH TOKEN
# ==========================================================
def logout_user(db: Session, refresh_token: str) -> None:
    """
    Revokes the supplied refresh token.
    """

    try:
        token_hash = hash_refresh_token(refresh_token)

        token_record = cast(
            RefreshTokenDB | None,
            db.query(RefreshTokenDB)
            .filter(RefreshTokenDB.token_hash == token_hash)
            .with_for_update()
            .first(),
        )

        if token_record is None or cast(bool, token_record.is_revoked):
            raise ValueError("Refresh token is invalid or already revoked")

        session_id = getattr(token_record, "session_id")
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("Refresh token is invalid or already revoked")

        db.query(RefreshTokenDB).filter(
            RefreshTokenDB.session_id == session_id,
            RefreshTokenDB.is_revoked.is_(False),
        ).update(
            {"is_revoked": True},
            synchronize_session=False,
        )

        db.commit()

    except ValueError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        logger.exception("Logout failed")
        raise RuntimeError("Unable to complete logout") from None


# ==========================================================
# 8. RESEND OTP
# ==========================================================
def resend_user_otp(db: Session, email: str) -> None:
    """
    Finds an unverified user and requests a new OTP.
    Commits the new OTP before attempting email delivery.
    """

    user = get_user_by_email(db, email)

    if user is None:
        raise ValueError("User not found")

    try:
        otp_code = otp_service.resend_otp(db, user)
        db.commit()

    except Exception:
        db.rollback()
        raise

    if not send_otp_email(
        email,
        otp_code,
        purpose="signup",
    ):
        logger.error("Resent signup OTP email delivery failed after database commit")
        queue_otp_email_retry(
            db,
            cast(int, user.id),
            email,
            "signup",
        )
        db.commit()
        raise OtpEmailDeliveryPending(
            "OTP email delivery is queued for retry; wait for the email."
        )


# ==========================================================
# 9. REQUEST PASSWORD RESET
# ==========================================================
def request_password_reset(db: Session, email: str) -> None:
    """
    Generates and sends a password-reset OTP.
    Uses generic handling to avoid revealing whether an email exists.
    """

    otp_code: str | None = None
    try:
        user = cast(
            UserDB | None,
            db.query(UserDB).filter(UserDB.email == email).with_for_update().first(),
        )

        if user is None or not cast(bool, user.is_verified):
            db.rollback()
            return

        now = datetime.datetime.now(datetime.timezone.utc)
        one_hour_ago = now - datetime.timedelta(hours=1)

        recent_otps = cast(
            list[OTPDB],
            db.query(OTPDB)
            .filter(
                OTPDB.user_id == user.id,
                OTPDB.purpose == "password_reset",
                OTPDB.created_at >= one_hour_ago,
            )
            .order_by(OTPDB.created_at.desc())
            .all(),
        )

        if len(recent_otps) >= otp_service.MAX_OTP_REQUESTS_PER_HOUR:
            db.rollback()
            return

        if recent_otps:
            latest_otp_time = cast(
                datetime.datetime | None,
                recent_otps[0].created_at,
            )

            if latest_otp_time is not None:
                if latest_otp_time.tzinfo is None:
                    latest_otp_time = latest_otp_time.replace(
                        tzinfo=datetime.timezone.utc
                    )

                elapsed = (now - latest_otp_time).total_seconds()

                if elapsed < otp_service.RESEND_COOLDOWN_SECONDS:
                    db.rollback()
                    return

        otp_code = otp_service.create_and_save_otp(
            db,
            user,
            purpose="password_reset",
        )

        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error(
            "Password reset OTP request failed (error type=%s)",
            type(exc).__name__,
        )
        raise RuntimeError("Unable to process password reset request") from None

    if otp_code is None:
        raise RuntimeError("Password reset OTP was not created")

    try:
        delivery_succeeded = send_otp_email(
            email,
            otp_code,
            purpose="password_reset",
        )
    except Exception as exc:
        logger.error(
            "Password reset OTP email delivery failed (error type=%s)",
            type(exc).__name__,
        )
        queue_otp_email_retry(
            db,
            cast(int, user.id),
            email,
            "password_reset",
        )
        db.commit()
        return

    if not delivery_succeeded:
        logger.error("Password reset OTP email delivery failed after database commit")
        queue_otp_email_retry(
            db,
            cast(int, user.id),
            email,
            "password_reset",
        )
        db.commit()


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

    try:
        user = cast(
            UserDB | None,
            db.query(UserDB).filter(UserDB.email == email).with_for_update().first(),
        )

        if user is None or not cast(bool, user.is_verified):
            raise ValueError("Invalid email or OTP")

        success, _ = otp_service.verify_user_otp(
            db,
            user,
            otp_code,
            purpose="password_reset",
        )

        if not success:
            db.commit()
            raise ValueError("Invalid email or OTP")

        setattr(
            user,
            "hashed_password",
            get_password_hash(new_password),
        )

        db.query(RefreshTokenDB).filter(
            RefreshTokenDB.user_id == user.id,
            RefreshTokenDB.is_revoked.is_(False),
        ).update(
            {"is_revoked": True},
            synchronize_session=False,
        )

        db.commit()

    except ValueError:
        db.rollback()
        raise

    except RuntimeError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        logger.exception("Password reset failed")
        raise RuntimeError("Unable to reset password") from None

    # ==========================================================


# 11. UPDATE USER NAME
# ==========================================================
def update_user_name(
    db: Session,
    user: UserDB,
    new_name: str,
) -> UserDB:
    """Update the authenticated user's name."""
    try:
        normalized = new_name.strip()
        if len(normalized) < 2:
            raise ValueError("Name must be at least 2 characters")

        setattr(user, "name", normalized)
        db.commit()
        db.refresh(user)
        return user

    except ValueError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        logger.exception("Name update failed")
        raise RuntimeError("Unable to update name") from None


# ==========================================================
# 12. UPDATE USER EMAIL
# ==========================================================
def update_user_email(
    db: Session,
    user: UserDB,
    new_email: str,
) -> UserDB:
    """Update the authenticated user's email."""
    try:
        normalized_email = new_email.strip().lower()

        if normalized_email == str(getattr(user, "email")).lower():
            raise ValueError("New email is the same as the current email")

        existing = db.query(UserDB).filter(UserDB.email == normalized_email).first()
        if existing is not None:
            raise ValueError("Email already registered")

        setattr(user, "email", normalized_email)
        db.commit()
        db.refresh(user)
        return user

    except ValueError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        logger.exception("Email update failed")
        raise RuntimeError("Unable to update email") from None


# ==========================================================
# 13. UPDATE USER PASSWORD
# ==========================================================
def update_user_password(
    db: Session,
    user: UserDB,
    current_password: str,
    new_password: str,
) -> None:
    """Update the authenticated user's password after verifying current password."""
    try:
        hashed_password = cast(str | None, getattr(user, "hashed_password", None))
        if not hashed_password or not verify_password(
            current_password,
            hashed_password,
        ):
            raise ValueError("Current password is incorrect")

        if current_password == new_password:
            raise ValueError("New password must be different from current password")

        setattr(
            user,
            "hashed_password",
            get_password_hash(new_password),
        )

        # Revoke all active sessions (force re-login) for security
        db.query(RefreshTokenDB).filter(
            RefreshTokenDB.user_id == user.id,
            RefreshTokenDB.is_revoked.is_(False),
        ).update(
            {"is_revoked": True},
            synchronize_session=False,
        )

        db.commit()

    except ValueError:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        logger.exception("Password update failed")
        raise RuntimeError("Unable to update password") from None
