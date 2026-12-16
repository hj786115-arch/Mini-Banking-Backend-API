import jwt
import bcrypt
import hashlib  # ADDED
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.session import get_db
from app.models.user import UserDB


# ==========================================
# 1. PASSWORD HASHING (Modern Bcrypt)
# ==========================================
def get_password_hash(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"), hashed_password.encode("utf-8")
    )


# ==========================================
# 2. ACCESS TOKEN GENERATION
# ==========================================
def create_access_token(data: dict) -> str:
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    # ADDED: Identify this JWT as an access token.
    to_encode.update(
        {
            "exp": expire,
            "token_type": "access",
        }
    )

    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


# ==========================================
# 3. REFRESH TOKEN GENERATION
# ==========================================
def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()

    # ADDED: Refresh tokens have a longer validity.
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    to_encode.update(
        {
            "exp": expire,
            "token_type": "refresh",
        }
    )

    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


# ==========================================
# 4. REFRESH TOKEN HASHING
# ==========================================
def hash_refresh_token(token: str) -> str:
    # ADDED: Store only the SHA-256 hash in the database.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ==========================================
# 5. PROTECTED ROUTES DEPENDENCY
# ==========================================
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # Decode the token
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )

        email = payload.get("sub")
        token_type = payload.get("token_type")

        # CHANGED: Protected routes only accept access tokens.
        if not isinstance(email, str) or token_type != "access":
            raise credentials_exception

    except jwt.PyJWTError:
        raise credentials_exception

    # Find the user in the database
    user = db.query(UserDB).filter(UserDB.email == email).first()

    if user is None:
        raise credentials_exception

    return user


# ==========================================
# 6. ADMIN AUTHORIZATION
# ==========================================
def get_current_admin(current_user: UserDB = Depends(get_current_user)) -> UserDB:
    if getattr(current_user, "role", None) != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin privileges required"
        )

    return current_user
