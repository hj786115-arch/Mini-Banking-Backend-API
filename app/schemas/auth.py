from pydantic import BaseModel, EmailStr, Field
from typing import Literal


# Register karte waqt ka data
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2)
    email: EmailStr
    password: str = Field(..., min_length=6)
    role: Literal["admin", "user"] = (
        "user"  # By default user, admin bhi bana sakte hain
    )
    tenant_id: int


# OTP verify karte waqt ka data
class OTPVerify(BaseModel):
    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6)


# Login ke baad response mein Token milega
class TokenResponse(BaseModel):
    access_token: str
    token_type: str
