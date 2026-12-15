from pydantic import BaseModel, Field, ConfigDict  # noqa: I001
from decimal import Decimal
from typing import Literal


class AccountCreate(BaseModel):
    account_type: Literal["savings", "current"] = "savings"


class AccountResponse(BaseModel):
    id: int
    account_number: str
    balance: Decimal
    account_type: str
    user_id: int
    tenant_id: int

    model_config = ConfigDict(from_attributes=True)
