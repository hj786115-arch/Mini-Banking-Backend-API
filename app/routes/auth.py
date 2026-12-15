from typing import Annotated

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import UserRegister, OTPVerify, TokenResponse

# Sara business logic ab auth_service se aayega
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ==========================================================
# 1. REGISTER API
# ==========================================================
@router.post("/register", status_code=201)
def register(
    user_data: UserRegister,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        # Service ko call karo: duplicate check, password hash, user save,
        # OTP generate + DB save + email/console par bhejna — sab wahan hota hai
        auth_service.register_user(db, user_data)

    except ValueError as e:
        # Agar email pehle se registered hai to 400 Bad Request
        raise HTTPException(status_code=400, detail=str(e))

    except Exception:
        # Koi aur unexpected DB error ho to 500
        raise HTTPException(status_code=500, detail="Registration failed")

    return {"message": "User registered. Please check console/email for OTP."}


# ==========================================================
# 2. VERIFY OTP API
# ==========================================================
@router.post("/verify-otp")
def verify_otp(
    data: OTPVerify,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        # Service OTP verify karegi (match, expiry, used status) aur user verified karegi
        auth_service.verify_user(db, data.email, data.otp_code)

    except ValueError as e:
        message = str(e)
        # User na mile to 404, baqi OTP errors par 400
        if message == "User not found":
            raise HTTPException(status_code=404, detail=message)
        raise HTTPException(status_code=400, detail=message)

    return {"message": "Account verified successfully! You can login now."}


# ==========================================================
# 3. LOGIN API (Returns JWT)
# ==========================================================
@router.post("/login", response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    try:
        # Service email/password check karegi, verified status dekhegi,
        # aur JWT token bana kar degi
        access_token = auth_service.login_user(
            db=db,
            email=form_data.username,
            password=form_data.password,
        )

    except ValueError as e:
        message = str(e)
        # Galat email/password par 401 Unauthorized
        if message == "Incorrect email or password":
            raise HTTPException(status_code=401, detail=message)
        # Account verify nahi hua to 403 Forbidden
        if message == "Please verify your account with OTP first":
            raise HTTPException(status_code=403, detail=message)
        raise HTTPException(status_code=400, detail=message)

    return TokenResponse(access_token=access_token, token_type="bearer")
