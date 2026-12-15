from sqlalchemy import Column, Integer, Numeric, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.db.base import Base


class TransactionDB(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)

    # Transfer ke liye dono accounts; Deposit (webhook) ke liye from_account_id NULL hoga
    from_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)
    to_account_id = Column(Integer, ForeignKey("bank_accounts.id"), nullable=True)

    amount = Column(Numeric(12, 2), nullable=False)
    transaction_type = Column(String, default="transfer")  # "transfer" ya "deposit"
    status = Column(String, default="success")  # "success", "failed", "pending"

    # Multi-tenancy: kis branch/tenant ka transaction hai
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Optional relationships (agar queries mein easily use karna ho)
    from_account = relationship("BankAccountDB", foreign_keys=[from_account_id])
    to_account = relationship("BankAccountDB", foreign_keys=[to_account_id])
    tenant = relationship("TenantDB")
