from pydantic import BaseModel, EmailStr, Field


# Registration request data
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2)
    email: EmailStr
    password: str = Field(..., min_length=6)


# OTP verification request data
class OTPVerify(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6)


# Resend OTP request
class OTPResendRequest(BaseModel):
    email: EmailStr


# Login and refresh response
class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


# Refresh token request
class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


# Logout request
class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


# ADDED: Forgot password request
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


# ADDED: Reset password request
class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=8)
