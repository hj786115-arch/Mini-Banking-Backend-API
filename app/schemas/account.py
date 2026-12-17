from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# ==========================================================
# 1. ACCOUNT CREATION REQUEST
# ==========================================================
class AccountCreate(BaseModel):
    account_type: Literal["savings", "current"] = "savings"


class AccountStatusUpdate(BaseModel):
    is_frozen: bool


# ==========================================================
# 2. ACCOUNT RESPONSE
# ==========================================================
class AccountResponse(BaseModel):
    id: int = Field(gt=0)
    account_number: str = Field(min_length=1)
    balance: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    account_type: Literal["savings", "current"]
    is_frozen: bool = False

    user_id: int = Field(gt=0)
    tenant_id: int = Field(gt=0)

    # Branch may be null for legacy accounts
    branch_id: int | None = Field(default=None, gt=0)

    model_config = ConfigDict(from_attributes=True)
