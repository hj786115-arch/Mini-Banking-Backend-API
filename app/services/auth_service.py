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
# 1. USER KO EMAIL SE DHOONDHNA
# ==========================================================
def get_user_by_email(db: Session, email: str) -> UserDB | None:
    """Database mein email se user dhondta hai."""
    return db.query(UserDB).filter(UserDB.email == email).first()


# ==========================================================
# 2. NAYA USER REGISTER KARNA
# ==========================================================
def register_user(db: Session, user_data: UserRegister) -> UserDB:
    """
    Naya user banata hai, password hash karta hai,
    aur OTP bana kar bhejta hai (OTPDB mein save hota hai).
    Agar email pehle se mojood ho to ValueError raise karta hai.
    """
    # 1. Check karo email pehle se registered hai ya nahi
    existing_user = get_user_by_email(db, user_data.email)
    if existing_user:
        raise ValueError("Email already registered")

    # 2. Naya user object banao (abhi verified nahi hai)
    new_user = UserDB(
        name=user_data.name,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),  # Password hash karo
        role=user_data.role,
        tenant_id=user_data.tenant_id,
        is_verified=False,
    )

    try:
        # 3. User ko DB mein add karo aur flush karo (taake user.id mil jaye)
        db.add(new_user)
        db.flush()  # Commit se pehle ID generate karwane ke liye

        # 4. OTP banao, OTPDB mein save karo aur email/console par bhejo
        otp_service.create_and_save_otp(db, new_user)

        # 5. Dono cheezein (User + OTP) ek sath commit karo
        db.commit()
        db.refresh(new_user)  # DB se latest data wapas load karo

    except Exception:
        db.rollback()  # Koi masla ho to sab wapas rollback kar do
        raise

    return new_user


# ==========================================================
# 3. OTP VERIFY KARNA
# ==========================================================
def verify_user(db: Session, email: str, otp_code: str) -> None:
    """
    User ka OTP verify karta hai.
    Masla ho to ValueError raise karta hai.
    """
    # 1. User dhundo
    user = get_user_by_email(db, email)
    if user is None:
        raise ValueError("User not found")

    # 2. Agar pehle se verified hai to dobara verify ki zaroorat nahi
    if getattr(user, "is_verified", False):
        raise ValueError("User already verified")

    # 3. OTP service se verify karwao
    success, error_message = otp_service.verify_user_otp(db, user, otp_code)
    if not success:
        raise ValueError(error_message)

    # 4. Sab theek raha to changes save kar do (is_verified=True, OTP used)
    db.commit()


# ==========================================================
# 4. LOGIN KARNA AUR JWT TOKEN DENA
# ==========================================================
def login_user(db: Session, email: str, password: str) -> str:
    """
    Email aur password check karta hai.
    Sahi hone par JWT access token return karta hai.
    """
    # 1. User dhundo
    user = get_user_by_email(db, email)
    if not user:
        raise ValueError("Incorrect email or password")

    # 2. Password verify karo
    hashed_password = getattr(user, "hashed_password", None)
    if not hashed_password or not verify_password(password, hashed_password):
        raise ValueError("Incorrect email or password")

    # 3. Check karo account verified hai ya nahi
    if not getattr(user, "is_verified", False):
        raise ValueError("Please verify your account with OTP first")

    # 4. JWT token banao (email, role, tenant_id ke sath)
    access_token = create_access_token(
        data={
            "sub": user.email,
            "role": getattr(user, "role", None),
            "tenant_id": getattr(user, "tenant_id", None),
        }
    )
    return access_token
