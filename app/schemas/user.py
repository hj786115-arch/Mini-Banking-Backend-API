from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=50,
    )

    email: EmailStr

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class UserResponse(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=2, max_length=50)
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)
