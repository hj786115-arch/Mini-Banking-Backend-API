from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Boolean,
    text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


MAX_ACCOUNT_BALANCE = Decimal("9999999999.99")


class BankAccountDB(Base):
    __tablename__ = "bank_accounts"

    __table_args__ = (
        CheckConstraint(
            "balance >= 0",
            name="ck_bank_accounts_balance_nonnegative",
        ),
        CheckConstraint(
            "account_type IN ('savings', 'current')",
            name="ck_bank_accounts_valid_type",
        ),
    )

    id = Column(Integer, primary_key=True)

    account_number = Column(
        String,
        unique=True,
        index=True,
        nullable=False,
    )

    balance = Column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default=text("0.00"),
    )

    account_type = Column(
        String,
        nullable=False,
        default="savings",
        server_default=text("'savings'"),
    )

    is_frozen = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    tenant_id = Column(
        Integer,
        ForeignKey("tenants.id"),
        nullable=False,
    )

    # Branch where this account belongs
    branch_id = Column(
        Integer,
        ForeignKey("branches.id"),
        nullable=True,
        index=True,
    )

    # Relationship with account owner
    owner = relationship(
        "UserDB",
        back_populates="accounts",
    )

    # Relationship with branch
    branch = relationship(
        "BranchDB",
        back_populates="accounts",
    )
