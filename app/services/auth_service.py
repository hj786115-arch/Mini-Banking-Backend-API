import datetime
from sqlalchemy.orm import Session

from app.models.user import UserDB
from app.schemas.auth import UserRegister
from app.config.security import (
    get_password_hash,
    verify_password,
    create_access_token,
)
from app.services import otp_service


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
    Creates a new user, hashes the password, and generates and sends an OTP
    that is saved in the OTPDB table.
    Raises ValueError if the email is already registered.
    """
    # 1. Check whether the email is already registered
    existing_user = get_user_by_email(db, user_data.email)
    if existing_user:
        raise ValueError("Email already registered")

    # 2. Create a new user object (not yet verified)
    new_user = UserDB(
        name=user_data.name,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),  # Hash the password
        role=user_data.role,
        tenant_id=user_data.tenant_id,
        is_verified=False,
    )

    try:
        # 3. Add the user to the database and flush to obtain user.id
        db.add(new_user)
        db.flush()  # Generate the ID before the commit

        # 4. Generate and save the OTP, then send it by email or print it to the console
        otp_service.create_and_save_otp(db, new_user)

        # 5. Commit both records (User and OTP) together
        db.commit()
        db.refresh(new_user)  # Reload the latest data from the database

    except Exception:
        db.rollback()  # Roll back everything if an error occurs
        raise

    return new_user


# ==========================================================
# 3. VERIFY OTP
# ==========================================================
def verify_user(db: Session, email: str, otp_code: str) -> None:
    """
    Verifies the user's OTP.
    Raises ValueError if verification fails.
    """
    # 1. Find the user
    user = get_user_by_email(db, email)
    if user is None:
        raise ValueError("User not found")

    # 2. Skip verification if the user is already verified
    if getattr(user, "is_verified", False):
        raise ValueError("User already verified")

    # 3. Verify through the OTP service
    success, error_message = otp_service.verify_user_otp(db, user, otp_code)
    if not success:
        raise ValueError(error_message)

    # 4. Save changes if successful (set is_verified=True and mark the OTP as used)
    db.commit()


# ==========================================================
# 4. LOGIN AND ISSUE JWT TOKEN
# ==========================================================
def login_user(db: Session, email: str, password: str) -> str:
    """
    Checks the email and password.
    Returns a JWT access token when credentials are valid.
    """
    # 1. Find the user
    user = get_user_by_email(db, email)
    if not user:
        raise ValueError("Incorrect email or password")

    # 2. Verify the password
    hashed_password = getattr(user, "hashed_password", None)
    if not hashed_password or not verify_password(password, hashed_password):
        raise ValueError("Incorrect email or password")

    # 3. Check whether the account is verified
    if not getattr(user, "is_verified", False):
        raise ValueError("Please verify your account with OTP first")

    # 4. Create a JWT token with email, role, and tenant_id
    access_token = create_access_token(
        data={
            "sub": user.email,
            "role": getattr(user, "role", None),
            "tenant_id": getattr(user, "tenant_id", None),
        }
    )
    return access_token
