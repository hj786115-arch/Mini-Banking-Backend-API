from sqlalchemy import Column, Integer, Numeric, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base


class TransactionDB(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)

    # Both accounts are set for transfers; from_account_id is NULL for webhook deposits
    from_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)
    to_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)

    amount = Column(Numeric(12, 2), nullable=False)
    transaction_type = Column(String, default="transfer")  # "transfer" or "deposit"
    status = Column(String, default="success")  # "success", "failed", or "pending"

    # Multi-tenancy: identifies the branch/tenant for the transaction
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Optional relationships for easier queries
    from_account = relationship("BankAccountDB", foreign_keys=[from_account_id])
    to_account = relationship("BankAccountDB", foreign_keys=[to_account_id])
    tenant = relationship("TenantDB")
