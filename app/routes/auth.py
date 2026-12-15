from typing import Annotated

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import UserRegister, OTPVerify, TokenResponse

# All authentication business logic now comes from auth_service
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
        # Call the service: duplicate check, password hash, user save,
        # OTP generation and database/email or console delivery happen there
        auth_service.register_user(db, user_data)

    except ValueError as e:
        # Return 400 Bad Request if the email is already registered
        raise HTTPException(status_code=400, detail=str(e))

    except Exception:
        # Return 500 for any other unexpected database error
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
        # The service verifies the OTP (match, expiry, and used status) and verifies the user
        auth_service.verify_user(db, data.email, data.otp_code)

    except ValueError as e:
        message = str(e)
        # Return 404 if the user is not found; return 400 for other OTP errors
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
        # The service checks the email/password, verifies account status,
        # and generates a JWT token
        access_token = auth_service.login_user(
            db=db,
            email=form_data.username,
            password=form_data.password,
        )

    except ValueError as e:
        message = str(e)
        # Return 401 Unauthorized for an incorrect email/password
        if message == "Incorrect email or password":
            raise HTTPException(status_code=401, detail=message)
        # Return 403 Forbidden if the account is not verified
        if message == "Please verify your account with OTP first":
            raise HTTPException(status_code=403, detail=message)
        raise HTTPException(status_code=400, detail=message)

    return TokenResponse(access_token=access_token, token_type="bearer")
