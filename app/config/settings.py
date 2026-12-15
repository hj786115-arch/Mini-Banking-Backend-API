import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    SECRET_KEY: str = os.getenv("SECRET_KEY", "MY_SUPER_key_123")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")


settings = Settings()

if not settings.SECRET_KEY:
    raise ValueError("SECRET_KEY is missing from .env")

if not settings.DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")
