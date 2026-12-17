import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, cast

import bcrypt
import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.session import get_db
from app.models.refresh_token import RefreshTokenDB
from app.models.user import UserDB


# ==========================================
# 1. PASSWORD HASHING (BCRYPT)
# ==========================================
def get_password_hash(password: str) -> str:
    password_bytes = password.encode("utf-8")

    # Bcrypt supports a maximum of 72 password bytes.
    if len(password_bytes) > 72:
        raise ValueError("Password cannot exceed 72 bytes.")

    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)

    return hashed.decode("utf-8")


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    password_bytes = plain_password.encode("utf-8")

    # Reject passwords exceeding bcrypt's byte limit.
    if len(password_bytes) > 72:
        return False

    try:
        return bcrypt.checkpw(
            password_bytes,
            hashed_password.encode("utf-8"),
        )

    except (ValueError, TypeError):
        # Invalid stored hashes must not crash login.
        return False


# ==========================================
# 2. ACCESS TOKEN GENERATION
# ==========================================
def create_access_token(data: dict[str, Any]) -> str:
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    to_encode.update(
        {
            "exp": expire,
            "token_type": "access",
            "jti": uuid.uuid4().hex,
        }
    )

    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    return encoded_jwt


# ==========================================
# 3. REFRESH TOKEN GENERATION
# ==========================================
def create_refresh_token(data: dict[str, Any]) -> str:
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    to_encode.update(
        {
            "exp": expire,
            "token_type": "refresh",
            "jti": uuid.uuid4().hex,
        }
    )

    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    return encoded_jwt


# ==========================================
# 4. REFRESH TOKEN HASHING
# ==========================================
def hash_refresh_token(token: str) -> str:
    # Only the SHA-256 hash is stored in the database.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ==========================================
# 5. PROTECTED ROUTES DEPENDENCY
# ==========================================
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/auth/login",
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> UserDB:

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # 1. Decode and validate JWT.
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )

        email = payload.get("sub")
        token_type = payload.get("token_type")
        session_id = payload.get("sid")

        # Only access tokens are accepted here.
        if not isinstance(email, str) or not email.strip():
            raise credentials_exception

        if token_type != "access":
            raise credentials_exception

        if not isinstance(session_id, str) or not session_id:
            raise credentials_exception

    except jwt.PyJWTError:
        raise credentials_exception

    # 2. Reject access tokens belonging to revoked or expired sessions.
    active_session = (
        db.query(RefreshTokenDB)
        .filter(
            RefreshTokenDB.session_id == session_id,
            RefreshTokenDB.is_revoked.is_(False),
            RefreshTokenDB.expires_at > datetime.now(timezone.utc),
        )
        .first()
    )

    if active_session is None:
        raise credentials_exception

    # 3. Find the latest user record in the database.
    user = cast(
        UserDB | None,
        db.query(UserDB)
        .filter(UserDB.email == email)
        .first(),
    )

    if user is None:
        raise credentials_exception

    # 4. Unverified users cannot access protected routes.
    if not cast(bool, user.is_verified):
        raise credentials_exception

    return user


# ==========================================
# 6. ADMIN AUTHORIZATION
# ==========================================
def get_current_admin(
    current_user: UserDB = Depends(get_current_user),
) -> UserDB:

    if cast(str, getattr(current_user, "role")) != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )

    return current_user
