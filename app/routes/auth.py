import secrets  # CHANGED: random ki jagah secure OTP generation ke liye
import smtplib
import datetime
from typing import Annotated, cast

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import UserDB
from app.models.otp import OTPDB
from app.schemas.auth import UserRegister, OTPVerify, TokenResponse
from app.config.security import get_password_hash, verify_password, create_access_token
from app.services.email_service import send_otp_email
from app.config.settings import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ==========================================
# 1. REGISTER API
# ==========================================
@router.post("/register", status_code=201)
def register(
    user_data: UserRegister,
    db: Annotated[Session, Depends(get_db)],
):
    existing_user = db.query(UserDB).filter(UserDB.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    # CHANGED: Secure OTP generation
    otp = str(secrets.randbelow(900000) + 100000)

    # Mock print sirf development mode mein chalega
    if settings.ENVIRONMENT == "development":
        print(f"\n📧 [MOCK EMAIL] OTP for {user_data.email} is: {otp}\n")

    new_user = UserDB(
        name=user_data.name,
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        role=user_data.role,
        tenant_id=user_data.tenant_id,
        otp_code=otp,
        is_verified=False,
    )

    try:
        # CHANGED: Flush obtains user.id before commit
        db.add(new_user)
        db.flush()

        otp_record = OTPDB(
            user_id=new_user.id,
            otp_code=otp,
            expires_at=datetime.datetime.now(datetime.UTC)
            + datetime.timedelta(minutes=10),
            is_used=False,
        )

        db.add(otp_record)

        # CHANGED: Save user and OTP together
        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Registration failed")

    try:
        send_otp_email(user_data.email, otp)
    except (smtplib.SMTPException, TimeoutError, OSError) as e:
        print(f"Email send failed. Error: {e}")

    return {"message": "User registered. Please check console/email for OTP."}


# ==========================================
# 2. VERIFY OTP API
# ==========================================
@router.post("/verify-otp")
def verify_otp(
    data: OTPVerify,
    db: Annotated[Session, Depends(get_db)],
):
    # 1. Find user
    user = db.query(UserDB).filter(UserDB.email == data.email).first()

    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if getattr(user, "is_verified", False):
        raise HTTPException(status_code=400, detail="User already verified")

    # 2. Find latest unused OTP
    otp_record = (
        db.query(OTPDB)
        .filter(OTPDB.user_id == user.id, OTPDB.is_used.is_(False))
        .order_by(OTPDB.created_at.desc())
        .first()
    )

    # CHANGED: Check whether OTP record exists
    if otp_record is None:
        raise HTTPException(status_code=400, detail="Invalid OTP")

    # 3. Compare entered OTP with database OTP
    stored_otp = cast(str, otp_record.otp_code)  # CHANGED: Pylance typing fix

    if stored_otp != data.otp_code:
        raise HTTPException(status_code=400, detail="Invalid OTP")

    # 4. Check OTP expiry
    expires_at = cast(datetime.datetime, otp_record.expires_at)  # ADDED

    # ADDED: Handle old naive timestamps (only if stored as UTC)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=datetime.UTC)

    # CHANGED: Compare both timestamps in UTC
    now = datetime.datetime.now(datetime.UTC)

    if expires_at < now:
        raise HTTPException(status_code=400, detail="OTP expired")

    # 5. Mark OTP as used and verify account
    setattr(otp_record, "is_used", True)
    setattr(user, "is_verified", True)
    setattr(user, "otp_code", None)

    db.commit()

    return {"message": "Account verified successfully! You can login now."}


# ==========================================
# 3. LOGIN API (Returns JWT)
# ==========================================
@router.post("/login", response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(UserDB).filter(UserDB.email == form_data.username).first()

    if not user:
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    hashed_password = getattr(user, "hashed_password", None)

    if not hashed_password or not verify_password(form_data.password, hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    if not getattr(user, "is_verified", False):
        raise HTTPException(
            status_code=403, detail="Please verify your account with OTP first"
        )

    access_token = create_access_token(
        data={
            "sub": user.email,
            "role": getattr(user, "role", None),
            "tenant_id": getattr(user, "tenant_id", None),
        }
    )

    return {"access_token": access_token, "token_type": "bearer"}
