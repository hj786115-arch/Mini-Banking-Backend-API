import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    SECRET_KEY: str = os.getenv("SECRET_KEY", "MY_SUPER_KEY_123456@!?")
    ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ADDED: Backend-controlled default tenant.
    DEFAULT_TENANT_ID: int = int(os.getenv("DEFAULT_TENANT_ID", "1"))

    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")

    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")


settings = Settings()


if not settings.SECRET_KEY:
    raise ValueError("SECRET_KEY is missing from .env")

if not settings.DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")
