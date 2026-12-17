from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class BranchResponse(BaseModel):
    id: int = Field(gt=0)
    name: str = Field(min_length=1)
    code: str = Field(min_length=1)
    city: str = Field(min_length=1)

    model_config = ConfigDict(from_attributes=True)


class BranchCreateRequest(BaseModel):
    name: str = Field(min_length=1)
    code: str = Field(min_length=1)
    city: str = Field(min_length=1)

    @field_validator("name", "code", "city")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Branch values cannot be blank")
        return normalized


class BranchUpdateRequest(BaseModel):
    name: str | None = None
    code: str | None = None
    city: str | None = None

    @field_validator("name", "code", "city")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Branch values cannot be blank")
        return normalized

    @model_validator(mode="after")
    def require_update_field(self) -> "BranchUpdateRequest":
        if self.name is None and self.code is None and self.city is None:
            raise ValueError("At least one branch field must be provided")
        return self
