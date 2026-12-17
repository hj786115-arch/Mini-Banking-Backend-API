from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


# ==========================================================
# 1. INTERNAL BANK TRANSFER
# ==========================================================
class TransferRequest(BaseModel):
    from_account_id: int = Field(gt=0)
    to_account_id: int | None = Field(default=None, gt=0)
    to_account_number: str | None = Field(
        default=None,
        min_length=12,
        max_length=12,
        pattern=r"^\d{12}$",
    )

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
        description="Amount must be greater than zero",
    )

    @field_validator("to_account_number", mode="before")
    @classmethod
    def normalize_account_number(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        return "".join(value.split())

    @model_validator(mode="after")
    def require_one_recipient(self) -> "TransferRequest":
        if (self.to_account_id is None) == (self.to_account_number is None):
            raise ValueError(
                "Provide exactly one destination account ID or account number"
            )
        return self


# ==========================================================
# 2. DOMESTIC INTERBANK TRANSFER
# ==========================================================
class DomesticTransferRequest(BaseModel):
    from_account_id: int = Field(gt=0)

    beneficiary_iban: str = Field(
        min_length=24,
        max_length=24,
        pattern=r"^PK\d{2}[A-Z]{4}\d{16}$",
    )

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )

    payment_purpose: str = Field(
        min_length=3,
        max_length=140,
    )

    @field_validator("beneficiary_iban", mode="before")
    @classmethod
    def normalize_iban(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.replace(" ", "").strip().upper()
        return value

    @field_validator("payment_purpose")
    @classmethod
    def normalize_payment_purpose(cls, value: str) -> str:
        return value.strip()


# ==========================================================
# 3. INTERNATIONAL OUTWARD REMITTANCE
# ==========================================================
class InternationalTransferRequest(BaseModel):
    from_account_id: int = Field(gt=0)

    beneficiary_name: str = Field(
        min_length=2,
        max_length=120,
    )

    beneficiary_country: str = Field(
        min_length=2,
        max_length=2,
        pattern=r"^[A-Z]{2}$",
    )

    beneficiary_bank_name: str = Field(
        min_length=2,
        max_length=120,
    )

    beneficiary_account_identifier: str = Field(
        min_length=4,
        max_length=34,
    )

    swift_bic: str = Field(
        min_length=8,
        max_length=11,
        pattern=r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$",
    )

    destination_currency: str = Field(
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
    )

    # Database amount column supports only 2 decimal places.
    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )

    payment_purpose: str = Field(
        min_length=3,
        max_length=140,
    )

    @field_validator(
        "beneficiary_country",
        "swift_bic",
        "destination_currency",
        mode="before",
    )
    @classmethod
    def normalize_codes(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator(
        "beneficiary_account_identifier",
        mode="before",
    )
    @classmethod
    def normalize_account_identifier(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.replace(" ", "").strip()
        return value

    @field_validator(
        "beneficiary_name",
        "beneficiary_bank_name",
        "payment_purpose",
    )
    @classmethod
    def normalize_text_fields(cls, value: str) -> str:
        return value.strip()


# ==========================================================
# 4. DEPOSIT WEBHOOK REQUEST
# ==========================================================
class DepositWebhookRequest(BaseModel):
    account_id: int = Field(gt=0)

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )

    event: str = Field(
        min_length=1,
        max_length=100,
        description="Example: deposit.success",
    )

    # Unique event ID supplied by the payment provider
    provider_event_id: str = Field(
        min_length=1,
        max_length=150,
    )


# ==========================================================
# 5. TRANSACTION RESPONSE
# ==========================================================
class TransactionResponse(BaseModel):
    id: int = Field(gt=0)

    from_account_id: int | None = None
    to_account_id: int | None = None

    amount: Decimal = Field(
        gt=0,
        max_digits=18,
        decimal_places=2,
    )

    transaction_type: str
    status: str
    reversal_of_transaction_id: int | None = None

    tenant_id: int = Field(gt=0)

    from_branch_id: int | None = None
    to_branch_id: int | None = None

    payment_channel: str | None = None
    currency: str = "PKR"
    external_reference: str | None = None

    fee: Decimal = Field(
        default=Decimal("0.00"),
        ge=0,
        max_digits=18,
        decimal_places=2,
    )

    exchange_rate: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=18,
        decimal_places=8,
    )

    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def assume_utc_for_naive_created_at(cls, value: Any) -> Any:
        if isinstance(value, datetime) and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        if isinstance(value, str):
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed
        return value

    model_config = ConfigDict(from_attributes=True)
