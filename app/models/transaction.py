from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class TransactionDB(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        # Prevent processing the same provider event twice
        UniqueConstraint(
            "provider_name",
            "provider_event_id",
            name="uq_transaction_provider_event",
        ),
        UniqueConstraint(
            "tenant_id",
            "initiated_by_user_id",
            "idempotency_key",
            name="uq_transactions_transfer_idempotency",
        ),
        UniqueConstraint(
            "reversal_of_transaction_id",
            name="uq_transactions_single_reversal",
        ),
        CheckConstraint(
            "reversal_of_transaction_id IS NULL "
            "OR transaction_type = 'reversal'",
            name="ck_transactions_reversal_type",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_transactions_amount_positive",
        ),
        CheckConstraint(
            "fee >= 0",
            name="ck_transactions_fee_nonnegative",
        ),
        CheckConstraint(
            "destination_amount IS NULL OR destination_amount > 0",
            name="ck_transactions_destination_amount_positive",
        ),
        CheckConstraint(
            "exchange_rate IS NULL OR exchange_rate > 0",
            name="ck_transactions_exchange_rate_positive",
        ),
    )

    id = Column(Integer, primary_key=True)

    # Sender and receiver accounts
    from_account_id = Column(
        Integer,
        ForeignKey("bank_accounts.id"),
        nullable=True,
    )

    to_account_id = Column(
        Integer,
        ForeignKey("bank_accounts.id"),
        nullable=True,
    )

    amount = Column(
        Numeric(18, 2),
        nullable=False,
    )

    transaction_type = Column(
        String,
        nullable=False,
        default="transfer",
        server_default=text("'transfer'"),
    )

    status = Column(
        String,
        nullable=False,
        default="success",
        server_default=text("'success'"),
    )

    # Banking organization
    tenant_id = Column(
        Integer,
        ForeignKey("tenants.id"),
        nullable=False,
    )

    initiated_by_user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True,
    )

    idempotency_key = Column(
        String(128),
        nullable=True,
    )

    reversal_of_transaction_id = Column(
        Integer,
        ForeignKey(
            "transactions.id",
            name="fk_transactions_reversal_original",
        ),
        nullable=True,
    )

    # Sender and receiver branches
    from_branch_id = Column(
        Integer,
        ForeignKey("branches.id"),
        nullable=True,
    )

    to_branch_id = Column(
        Integer,
        ForeignKey("branches.id"),
        nullable=True,
    )

    # Payment channel: internal, raast, ibft, swift
    payment_channel = Column(
        String,
        nullable=True,
    )

    # Source currency
    currency = Column(
        String(3),
        nullable=False,
        default="PKR",
        server_default=text("'PKR'"),
    )

    # International payment destination amount
    destination_amount = Column(
        Numeric(18, 2),
        nullable=True,
    )

    # International destination currency
    destination_currency = Column(
        String(3),
        nullable=True,
    )

    # Exchange rate
    exchange_rate = Column(
        Numeric(18, 8),
        nullable=True,
    )

    # Transfer fee
    fee = Column(
        Numeric(18, 2),
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    # Payment purpose
    payment_purpose = Column(
        String(140),
        nullable=True,
    )

    # External bank/payment provider reference
    external_reference = Column(
        String,
        nullable=True,
        index=True,
    )

    # Payment provider identification
    provider_name = Column(
        String(50),
        nullable=True,
    )

    # Unique event ID received from payment provider
    provider_event_id = Column(
        String(150),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=text("CURRENT_TIMESTAMP"),
    )

    # Account relationships
    from_account = relationship(
        "BankAccountDB",
        foreign_keys=[from_account_id],
    )

    to_account = relationship(
        "BankAccountDB",
        foreign_keys=[to_account_id],
    )

    # Tenant relationship
    tenant = relationship("TenantDB")

    # Branch relationships
    from_branch = relationship(
        "BranchDB",
        foreign_keys=[from_branch_id],
    )

    to_branch = relationship(
        "BranchDB",
        foreign_keys=[to_branch_id],
    )
