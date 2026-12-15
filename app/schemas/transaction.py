from pydantic import BaseModel, Field, ConfigDict
from decimal import Decimal
from datetime import datetime
from typing import Optional


class TransferRequest(BaseModel):
    from_account_id: int = Field(..., gt=0)
    to_account_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0, description="Amount must be greater than 0")


class DepositWebhookRequest(BaseModel):
    account_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0)
    event: str = Field(..., description="Example: deposit.success")


class TransactionResponse(BaseModel):
    id: int
    from_account_id: Optional[int]
    to_account_id: Optional[int]
    amount: Decimal
    transaction_type: str
    status: str
    tenant_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
