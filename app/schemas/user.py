from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    name: str = Field(
        min_length=2,
        max_length=50,
        strip_whitespace=True,
    )

    email: EmailStr


class UserResponse(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=2, max_length=50)
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)
