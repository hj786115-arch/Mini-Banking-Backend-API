from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ==========================================================
# 1. USER REGISTRATION
# ==========================================================
class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    branch_id: int | None = Field(default=None, ge=1)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("password")
    @classmethod
    def validate_password_byte_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 UTF-8 bytes.")
        return value


# ==========================================================
# 2. OTP VERIFICATION
# ==========================================================
class OTPVerify(BaseModel):
    email: EmailStr
    otp_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


# ==========================================================
# 3. RESEND OTP
# ==========================================================
class OTPResendRequest(BaseModel):
    email: EmailStr


# ==========================================================
# 4. TOKEN RESPONSE
# ==========================================================
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthenticatedUserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: Literal["user", "admin"]
    tenant_id: int | None
    branch_id: int | None

    model_config = ConfigDict(from_attributes=True)


# ==========================================================
# 5. FORGOT PASSWORD
# ==========================================================
class ForgotPasswordRequest(BaseModel):
    email: EmailStr


# ==========================================================
# 6. RESET PASSWORD
# ==========================================================
class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp_code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password_byte_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password cannot exceed 72 UTF-8 bytes.")
        return value


# ==========================================================
# 7. PROFILE UPDATE
# ==========================================================
class UpdateNameRequest(BaseModel):
    new_name: str = Field(min_length=2, max_length=50)

    @field_validator("new_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank")
        return normalized


class UpdateEmailRequest(BaseModel):
    new_email: EmailStr


class UpdatePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)
