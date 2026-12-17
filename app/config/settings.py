import os
from urllib.parse import urlparse

from dotenv import load_dotenv


load_dotenv()


def get_int_setting(name: str, default: str) -> int:
    value = os.getenv(name, default)

    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a valid integer.") from exc


def get_float_setting(name: str, default: str) -> float:
    value = os.getenv(name, default)

    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a valid number.") from exc


class Settings:
    # ==========================================================
    # APPLICATION ENVIRONMENT
    # ==========================================================
    ENVIRONMENT: str = (
        os.getenv(
            "ENVIRONMENT",
            "development",
        )
        .strip()
        .lower()
    )

    # ==========================================================
    # SECURITY / JWT SETTINGS
    # ==========================================================
    SECRET_KEY: str = os.getenv("SECRET_KEY", "").strip()

    ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ==========================================================
    # TENANT SETTINGS
    # ==========================================================
    DEFAULT_TENANT_ID: int = get_int_setting(
        "DEFAULT_TENANT_ID",
        "1",
    )

    # ==========================================================
    # FRONTEND SETTINGS
    # ==========================================================
    FRONTEND_URL: str = (
        os.getenv(
            "FRONTEND_URL",
            "http://localhost:5173",
        )
        .strip()
        .rstrip("/")
    )

    # ==========================================================
    # DATABASE SETTINGS
    # ==========================================================
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "",
    ).strip()

    # ==========================================================
    # EMAIL / SMTP SETTINGS
    # ==========================================================
    EMAIL_MODE: str = (
        os.getenv(
            "EMAIL_MODE",
            "console" if ENVIRONMENT == "development" else "smtp",
        )
        .strip()
        .lower()
    )

    SMTP_HOST: str = os.getenv(
        "SMTP_HOST",
        "smtp.gmail.com",
    ).strip()

    SMTP_PORT: int = get_int_setting(
        "SMTP_PORT",
        "587",
    )

    SMTP_USER: str = os.getenv(
        "SMTP_USER",
        "",
    ).strip()

    SMTP_PASS: str = os.getenv(
        "SMTP_PASS",
        "",
    ).strip()

    SMTP_FROM: str = os.getenv(
        "SMTP_FROM",
        "",
    ).strip()

    # ==========================================================
    # PAYMENT WEBHOOK SETTINGS
    # ==========================================================
    PAYMENT_WEBHOOK_SECRET: str = os.getenv(
        "PAYMENT_WEBHOOK_SECRET",
        "",
    ).strip()

    PAYMENT_WEBHOOK_PROVIDER: str = os.getenv(
        "PAYMENT_WEBHOOK_PROVIDER",
        "orvian_test_provider",
    ).strip()

    PAYMENT_WEBHOOK_TOLERANCE_SECONDS: int = get_int_setting(
        "PAYMENT_WEBHOOK_TOLERANCE_SECONDS",
        "300",
    )

    # ==========================================================
    # ERROR TRACKING
    # ==========================================================
    SENTRY_DSN: str = os.getenv(
        "SENTRY_DSN",
        "",
    ).strip()

    SENTRY_TRACES_SAMPLE_RATE: float = get_float_setting(
        "SENTRY_TRACES_SAMPLE_RATE",
        "0",
    )


# ==========================================================
# INITIALIZE SETTINGS
# ==========================================================
settings = Settings()


# ==========================================================
# APPLICATION CONFIGURATION VALIDATION
# ==========================================================

# Environment validation
if settings.ENVIRONMENT not in (
    "development",
    "testing",
    "staging",
    "production",
):
    raise ValueError(
        "ENVIRONMENT must be development, testing, staging, or production."
    )


# Secret key validation
if not settings.SECRET_KEY:
    raise ValueError("SECRET_KEY is missing from .env")

if settings.SECRET_KEY == "MY_SUPER_KEY_123456@!?":
    raise ValueError("The default SECRET_KEY is not allowed. Set a secure key in .env.")

if settings.ENVIRONMENT in ("staging", "production") and len(
    settings.SECRET_KEY
) < 32:
    raise ValueError(
        "SECRET_KEY must contain at least 32 characters in staging and production."
    )


# Database validation
if not settings.DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")


# Tenant validation
if settings.DEFAULT_TENANT_ID <= 0:
    raise ValueError("DEFAULT_TENANT_ID must be greater than zero.")


# Frontend validation
if not settings.FRONTEND_URL:
    raise ValueError("FRONTEND_URL is missing from .env")

frontend_url = urlparse(settings.FRONTEND_URL)
if frontend_url.scheme not in ("http", "https") or not frontend_url.netloc:
    raise ValueError("FRONTEND_URL must be an absolute HTTP(S) URL.")

if settings.ENVIRONMENT in ("staging", "production") and frontend_url.scheme != "https":
    raise ValueError("FRONTEND_URL must use HTTPS in staging and production.")


# JWT expiry validation
if settings.ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise ValueError("ACCESS_TOKEN_EXPIRE_MINUTES must be greater than zero.")

if settings.REFRESH_TOKEN_EXPIRE_DAYS <= 0:
    raise ValueError("REFRESH_TOKEN_EXPIRE_DAYS must be greater than zero.")


# Email validation
if settings.EMAIL_MODE not in ("console", "smtp"):
    raise ValueError("EMAIL_MODE must be either console or smtp.")

if settings.ENVIRONMENT in ("staging", "production") and settings.EMAIL_MODE != "smtp":
    raise ValueError(
        "SMTP email mode is required in staging and production."
    )

if not settings.SMTP_HOST:
    raise ValueError("SMTP_HOST cannot be empty.")

if not 1 <= settings.SMTP_PORT <= 65535:
    raise ValueError("SMTP_PORT must be between 1 and 65535.")


# SMTP credentials validation when SMTP mode is enabled
if settings.EMAIL_MODE == "smtp":
    if not settings.SMTP_USER:
        raise ValueError("SMTP_USER is missing from .env")

    if not settings.SMTP_PASS:
        raise ValueError("SMTP_PASS is missing from .env")


# Payment webhook validation
if not settings.PAYMENT_WEBHOOK_PROVIDER:
    raise ValueError("PAYMENT_WEBHOOK_PROVIDER cannot be empty.")

if not 0 <= settings.SENTRY_TRACES_SAMPLE_RATE <= 1:
    raise ValueError(
        "SENTRY_TRACES_SAMPLE_RATE must be between 0 and 1."
    )

if settings.PAYMENT_WEBHOOK_TOLERANCE_SECONDS <= 0:
    raise ValueError("PAYMENT_WEBHOOK_TOLERANCE_SECONDS must be greater than zero.")
