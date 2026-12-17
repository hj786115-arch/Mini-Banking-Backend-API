import logging
import smtplib
from email.message import EmailMessage
from html import escape
from datetime import datetime, timedelta, timezone
from typing import cast

from sqlalchemy.orm import Session

from app.config.settings import settings
from app.models.email_outbox import EmailOutboxDB


logger = logging.getLogger(__name__)


# ==========================================================
# SEND OTP EMAIL
# ==========================================================
def send_otp_email(
    receiver_email: str,
    otp_code: str,
    purpose: str = "signup",
) -> bool:
    """
    Sends an OTP email for signup or password reset.

    purpose:
        signup         = Account verification
        password_reset = Password reset
    """

    # ==========================================================
    # 1. VALIDATE INPUT
    # ==========================================================
    if purpose not in ("signup", "password_reset"):
        logger.warning("Email send failed: Invalid OTP purpose")
        return False

    if not receiver_email or not otp_code.isdigit() or len(otp_code) != 6:
        logger.warning("Email send failed: Invalid email or OTP format")
        return False

    # ==========================================================
    # 2. SELECT EMAIL CONTENT BASED ON PURPOSE
    # ==========================================================
    if purpose == "signup":
        subject = "Verify Your ORVIAN BANK Account"
        heading = "Account Verification"
        message = "Use the following OTP to verify your ORVIAN BANK account."

    else:
        subject = "Reset Your ORVIAN BANK Password"
        heading = "Password Reset Request"
        message = "Use the following OTP to reset your ORVIAN BANK password."

    # ==========================================================
    # 3. CONSOLE MODE (DEVELOPMENT ONLY)
    # ==========================================================
    if settings.EMAIL_MODE == "console":
        if settings.ENVIRONMENT != "development":
            logger.error("Console email mode is not allowed outside development")
            return False

        print("=" * 50)
        print(f"[DEV CONSOLE] Email To : {receiver_email}")
        print(f"[DEV CONSOLE] Purpose  : {purpose}")
        print(f"[DEV CONSOLE] OTP Code : {otp_code}")
        print("=" * 50)

        return True

    # ==========================================================
    # 4. VALIDATE SMTP CONFIGURATION
    # ==========================================================
    if settings.EMAIL_MODE != "smtp":
        logger.error("Email send failed: Invalid EMAIL_MODE")
        return False

    smtp_user = settings.SMTP_USER
    smtp_pass = settings.SMTP_PASS
    sender = settings.SMTP_FROM or smtp_user

    if not smtp_user or not smtp_pass or not sender:
        logger.error("Email send failed: SMTP configuration is incomplete")
        return False

    # ==========================================================
    # 5. BUILD EMAIL MESSAGE
    # ==========================================================
    msg = EmailMessage()

    msg["From"] = sender
    msg["To"] = receiver_email
    msg["Subject"] = subject

    plain_body = f"""
{heading}

{message}

Your OTP: {otp_code}

This code is valid for 10 minutes.

Do not share this code with anyone.

If you did not request this action, you can ignore this email.
"""

    html_body = f"""
    <html>
        <body>
            <h2>{escape(heading)}</h2>

            <p>{escape(message)}</p>

            <h1 style="color: blue;">{escape(otp_code)}</h1>

            <p>This code is valid for 10 minutes.</p>

            <p>Do not share this code with anyone.</p>

            <p>
                If you did not request this action,
                you can ignore this email.
            </p>
        </body>
    </html>
    """

    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    # ==========================================================
    # 6. SEND EMAIL THROUGH SMTP
    # ==========================================================
    try:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=15,
        ) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(smtp_user, smtp_pass)
            server.send_message(msg)

        logger.info("OTP email sent successfully")
        return True

    except (smtplib.SMTPException, OSError) as exc:
        # Never log OTP or SMTP credentials.
        logger.error(
            "Email delivery failed: %s",
            type(exc).__name__,
        )
        return False


def queue_otp_email_retry(
    db: Session,
    user_id: int,
    receiver_email: str,
    purpose: str,
) -> None:
    """Queue an OTP email retry without storing the OTP plaintext."""
    if purpose not in ("signup", "password_reset"):
        return

    existing = (
        db.query(EmailOutboxDB)
        .filter(
            EmailOutboxDB.user_id == user_id,
            EmailOutboxDB.purpose == purpose,
            EmailOutboxDB.status == "pending",
        )
        .first()
    )
    if existing is not None:
        setattr(existing, "receiver_email", receiver_email)
        setattr(existing, "attempts", 0)
        setattr(existing, "last_error_type", None)
        setattr(existing, "next_attempt_at", datetime.now(timezone.utc))
        return

    db.add(
        EmailOutboxDB(
            user_id=user_id,
            receiver_email=receiver_email,
            purpose=purpose,
            status="pending",
            attempts=0,
        )
    )


def process_pending_email_retries(
    db: Session,
    limit: int = 20,
) -> int:
    """Process queued OTP email retries; returns the number of sent emails."""
    from app.models.user import UserDB
    from app.services import otp_service

    now = datetime.now(timezone.utc)
    pending = (
        db.query(EmailOutboxDB)
        .filter(
            EmailOutboxDB.status == "pending",
            EmailOutboxDB.next_attempt_at <= now,
            EmailOutboxDB.attempts < 5,
        )
        .order_by(EmailOutboxDB.next_attempt_at.asc())
        .limit(limit)
        .all()
    )

    sent_count = 0
    for item in pending:
        try:
            user = (
                db.query(UserDB)
                .filter(UserDB.id == item.user_id)
                .first()
            )
            if user is None:
                setattr(item, "status", "failed")
                setattr(item, "last_error_type", "UserNotFound")
                db.commit()
                continue

            purpose = cast(str, getattr(item, "purpose"))
            if purpose == "signup" and cast(
                bool,
                getattr(user, "is_verified"),
            ):
                setattr(item, "status", "failed")
                setattr(item, "last_error_type", "AccountAlreadyVerified")
                db.commit()
                continue

            otp_code = otp_service.create_and_save_otp(
                db,
                user,
                purpose=purpose,
            )
            db.commit()

            if send_otp_email(
                cast(str, getattr(item, "receiver_email")),
                otp_code,
                purpose=purpose,
            ):
                setattr(item, "status", "sent")
                setattr(item, "sent_at", now)
                db.commit()
                sent_count += 1
            else:
                attempts = cast(int, getattr(item, "attempts")) + 1
                setattr(item, "attempts", attempts)
                setattr(item, "last_error_type", "DeliveryFailed")
                setattr(
                    item,
                    "status",
                    "failed" if attempts >= 5 else "pending",
                )
                if attempts < 5:
                    setattr(
                        item,
                        "next_attempt_at",
                        now + timedelta(minutes=5 * attempts),
                    )
                db.commit()
        except Exception as exc:
            db.rollback()
            attempts = cast(int, getattr(item, "attempts")) + 1
            setattr(item, "attempts", attempts)
            setattr(item, "last_error_type", type(exc).__name__)
            setattr(
                item,
                "status",
                "failed" if attempts >= 5 else "pending",
            )
            if attempts < 5:
                setattr(
                    item,
                    "next_attempt_at",
                    datetime.now(timezone.utc)
                    + timedelta(minutes=5 * attempts),
                )
            db.commit()

    return sent_count
