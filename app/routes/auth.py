from typing import Annotated

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import (
    UserRegister,
    OTPVerify,
    OTPResendRequest,
    TokenResponse,
    RefreshTokenRequest,
    LogoutRequest,
    ForgotPasswordRequest,  # ADDED
    ResetPasswordRequest,  # ADDED
)

from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


# ==========================================================
# 1. REGISTER
# ==========================================================
@router.post("/register", status_code=201)
def register(
    user_data: UserRegister,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        auth_service.register_user(db, user_data)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except Exception:
        raise HTTPException(status_code=500, detail="Registration failed")

    return {"message": "User registered. Please check console/email for OTP."}


# ==========================================================
# 2. VERIFY OTP
# ==========================================================
@router.post("/verify-otp")
def verify_otp(
    data: OTPVerify,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        auth_service.verify_user(db, data.email, data.otp_code)

    except ValueError as e:
        message = str(e)

        if message == "User not found":
            raise HTTPException(status_code=404, detail=message)

        raise HTTPException(status_code=400, detail=message)

    return {"message": "Account verified successfully! You can login now."}


# ==========================================================
# 3. RESEND OTP
# ==========================================================
@router.post("/resend-otp")
def resend_otp(
    data: OTPResendRequest,
    db: Session = Depends(get_db),
):
    try:
        auth_service.resend_user_otp(db, data.email)

    except ValueError as e:
        message = str(e)

        if message == "User not found":
            raise HTTPException(status_code=404, detail=message)

        raise HTTPException(status_code=400, detail=message)

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="OTP email delivery failed. Please try again.",
        )

    return {"message": "A new OTP has been sent successfully."}


# ==========================================================
# 4. LOGIN
# ==========================================================
@router.post("/login", response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    try:
        tokens = auth_service.login_user(
            db=db,
            email=form_data.username,
            password=form_data.password,
        )

    except ValueError as e:
        message = str(e)

        if message == "Incorrect email or password":
            raise HTTPException(status_code=401, detail=message)

        if message == "Please verify your account with OTP first":
            raise HTTPException(status_code=403, detail=message)

        raise HTTPException(status_code=400, detail=message)

    return TokenResponse(**tokens)


# ==========================================================
# 5. REFRESH TOKEN
# ==========================================================
@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    data: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    try:
        tokens = auth_service.refresh_user_tokens(
            db=db,
            refresh_token=data.refresh_token,
        )

    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

    return TokenResponse(**tokens)


# ==========================================================
# 6. LOGOUT
# ==========================================================
@router.post("/logout")
def logout(
    data: LogoutRequest,
    db: Session = Depends(get_db),
):
    try:
        auth_service.logout_user(
            db=db,
            refresh_token=data.refresh_token,
        )

    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

    return {"message": "Successfully logged out."}


# ==========================================================
# 7. FORGOT PASSWORD
# ==========================================================
@router.post("/forgot-password")  # ADDED
def forgot_password(
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    try:
        request_password_reset = getattr(auth_service, "request_password_reset")
        request_password_reset(
            db=db,
            email=data.email,
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to process password reset request.",
        )

    # Same response whether email exists or not.
    return {
        "message": (
            "If an account exists for this email, a password reset code will be sent."
        )
    }


# ==========================================================
# 8. RESET PASSWORD
# ==========================================================
@router.post("/reset-password")  # ADDED
def reset_password(
    data: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    try:
        reset_password = getattr(auth_service, "reset_user_password")
        reset_password(
            db=db,
            email=data.email,
            otp_code=data.otp_code,
            new_password=data.new_password,
        )

    except ValueError:
        # Same error for unknown email or invalid OTP.
        raise HTTPException(
            status_code=400,
            detail="Invalid email or OTP.",
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to reset password.",
        )

    return {"message": "Password reset successfully. Please log in again."}
