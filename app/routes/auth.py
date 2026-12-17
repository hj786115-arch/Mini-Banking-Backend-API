import logging
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    HTTPException,
    Depends,
    Response,
    Request,
    Cookie,
)
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.config.security import get_current_user
from app.db.session import get_db
from app.config.settings import settings
from app.models.user import UserDB

from app.schemas.auth import (
    AuthenticatedUserResponse,
    UserRegister,
    OTPVerify,
    OTPResendRequest,
    TokenResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
)

from app.services import auth_service
from app.services.login_rate_limit import LoginRateLimitExceeded

from app.schemas.auth import (
    UpdateNameRequest,
    UpdateEmailRequest,
    UpdatePasswordRequest,
)


router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)


# Cookie configuration
COOKIE_NAME = "refresh_token"
COOKIE_PATH = "/auth"

COOKIE_SECURE = settings.ENVIRONMENT in ("staging", "production")
COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"


# Validate browser origin for cookie-authenticated requests
def validate_origin(request: Request) -> None:
    origin = request.headers.get("origin")

    expected_origin = settings.FRONTEND_URL.rstrip("/")

    if origin != expected_origin:
        raise HTTPException(
            status_code=403,
            detail="Invalid request origin",
        )


# Set refresh token in HttpOnly cookie
def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key=COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path=COOKIE_PATH,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )


# Clear refresh token cookie
def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=COOKIE_NAME,
        path=COOKIE_PATH,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
    )


@router.get("/me", response_model=AuthenticatedUserResponse)
def get_authenticated_user(
    current_user: Annotated[UserDB, Depends(get_current_user)],
) -> UserDB:
    return current_user


# REGISTER
@router.post(
    "/register",
    status_code=201,
    responses={202: {"description": "Account created; OTP email queued for retry"}},
)
def register(
    user_data: UserRegister,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        auth_service.register_user(db, user_data)

    except auth_service.OtpEmailDeliveryPending as exc:
        return JSONResponse(
            status_code=202,
            content={
                "message": str(exc),
                "email_delivery_pending": True,
            },
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Registration could not be completed. Please try again.",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Registration failed",
        ) from exc

    return {
        "message": "User registered. Please check your email for the OTP.",
        "email_delivery_pending": False,
    }


# VERIFY OTP
@router.post("/verify-otp")
def verify_otp(
    data: OTPVerify,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        auth_service.verify_user(
            db,
            data.email,
            data.otp_code,
        )

    except ValueError as exc:
        message = str(exc)

        if message == "User not found":
            raise HTTPException(
                status_code=404,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=400,
            detail=message,
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to verify account.",
        ) from exc

    return {"message": "Account verified successfully! You can login now."}


# RESEND OTP
@router.post(
    "/resend-otp",
    responses={202: {"description": "OTP email queued for retry"}},
)
def resend_otp(
    data: OTPResendRequest,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        auth_service.resend_user_otp(
            db,
            data.email,
        )

    except auth_service.OtpEmailDeliveryPending as exc:
        return JSONResponse(
            status_code=202,
            content={
                "message": str(exc),
                "email_delivery_pending": True,
            },
        )

    except ValueError as exc:
        message = str(exc)

        if message == "User not found":
            raise HTTPException(
                status_code=404,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=400,
            detail=message,
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="OTP email delivery failed. Please try again.",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to resend OTP.",
        ) from exc

    return {
        "message": "A new OTP has been sent successfully.",
        "email_delivery_pending": False,
    }


# LOGIN
@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
):
    # Validate frontend origin
    validate_origin(request)

    try:
        tokens = auth_service.login_user(
            db=db,
            email=form_data.username,
            password=form_data.password,
            client_ip=(request.client.host if request.client is not None else None),
        )

    except LoginRateLimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Please try again later.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc

    except ValueError as exc:
        message = str(exc)

        if message == "Incorrect email or password":
            raise HTTPException(
                status_code=401,
                detail=message,
            ) from exc

        if message == "Please verify your account with OTP first":
            raise HTTPException(
                status_code=403,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=400,
            detail=message,
        ) from exc

    except Exception as exc:
        logger.error(
            "Login processing failed (error type=%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=500,
            detail="Unable to process login request.",
        ) from exc

    # Store refresh token in HttpOnly cookie
    set_refresh_cookie(
        response,
        tokens["refresh_token"],
    )

    # Return only access token in JSON
    return TokenResponse(
        access_token=tokens["access_token"],
        token_type="bearer",
    )


# REFRESH
@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    refresh_token: Annotated[
        str | None,
        Cookie(alias=COOKIE_NAME),
    ] = None,
):
    validate_origin(request)

    if not refresh_token:
        clear_refresh_cookie(response)

        raise HTTPException(
            status_code=401,
            detail="Refresh token is missing",
        )

    try:
        tokens = auth_service.refresh_user_tokens(
            db=db,
            refresh_token=refresh_token,
        )

    except ValueError as exc:
        clear_refresh_cookie(response)

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired refresh token.",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to refresh session.",
        ) from exc

    # Update rotated refresh token cookie
    set_refresh_cookie(
        response,
        tokens["refresh_token"],
    )

    return TokenResponse(
        access_token=tokens["access_token"],
        token_type="bearer",
    )


# LOGOUT
@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    refresh_token: Annotated[
        str | None,
        Cookie(alias=COOKIE_NAME),
    ] = None,
):
    validate_origin(request)

    try:
        if refresh_token:
            auth_service.logout_user(
                db=db,
                refresh_token=refresh_token,
            )

    except ValueError:
        pass

    finally:
        # Always clear the browser cookie
        clear_refresh_cookie(response)

    return {"message": "Successfully logged out."}


# FORGOT PASSWORD
@router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        auth_service.request_password_reset(
            db=db,
            email=data.email,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to process password reset request.",
        ) from exc

    # Generic response prevents account enumeration
    return {
        "message": (
            "If an account exists for this email, a password reset code will be sent."
        )
    }


# RESET PASSWORD
@router.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        auth_service.reset_user_password(
            db=db,
            email=data.email,
            otp_code=data.otp_code,
            new_password=data.new_password,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid email or OTP.",
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to reset password.",
        ) from exc

    return {"message": "Password reset successfully. Please log in again."}


# ==========================================================
# UPDATE NAME
# ==========================================================
@router.patch("/me/name")
def update_name(
    data: UpdateNameRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    try:
        auth_service.update_user_name(db, current_user, data.new_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Unable to update name") from exc
    return {"message": "Name updated successfully."}


# ==========================================================
# UPDATE EMAIL
# ==========================================================
@router.patch("/me/email")
def update_email(
    data: UpdateEmailRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    try:
        auth_service.update_user_email(db, current_user, data.new_email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Unable to update email") from exc
    return {"message": "Email updated successfully."}


# ==========================================================
# UPDATE PASSWORD
# ==========================================================
@router.patch("/me/password")
def update_password(
    data: UpdatePasswordRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    try:
        auth_service.update_user_password(
            db,
            current_user,
            data.current_password,
            data.new_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail="Unable to update password"
        ) from exc
    return {"message": "Password updated successfully. Please login again."}
