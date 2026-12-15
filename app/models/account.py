from sqlalchemy import Column, Integer, String, Numeric, ForeignKey  # noqa: I001
from sqlalchemy.orm import relationship
from app.db.base import Base


class BankAccountDB(Base):
    __tablename__ = "bank_accounts"

    id = Column(Integer, primary_key=True, index=True)
    account_number = Column(String, unique=True, index=True, nullable=False)
    balance = Column(Numeric(12, 2), default=0.00)
    account_type = Column(String, default="savings")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)

    owner = relationship("UserDB", back_populates="accounts")
