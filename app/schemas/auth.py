from pydantic import BaseModel, EmailStr, Field
from typing import Literal


# Registration request data
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2)
    email: EmailStr
    password: str = Field(..., min_length=6)
    role: Literal["admin", "user"] = (
        "user"  # Defaults to user; admin can also be assigned
    )
    tenant_id: int


# OTP verification request data
class OTPVerify(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6)


# Token returned after login
class TokenResponse(BaseModel):
    access_token: str
    token_type: str
