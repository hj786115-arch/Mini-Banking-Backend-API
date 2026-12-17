from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class BranchDB(Base):
    __tablename__ = "branches"

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "name",
            name="uq_branches_tenant_name",
        ),
        UniqueConstraint(
            "tenant_id",
            "code",
            name="uq_branches_tenant_code",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_branches_name_not_empty",
        ),
        CheckConstraint(
            "length(trim(code)) > 0",
            name="ck_branches_code_not_empty",
        ),
        CheckConstraint(
            "length(trim(city)) > 0",
            name="ck_branches_city_not_empty",
        ),
    )

    id = Column(Integer, primary_key=True)

    name = Column(String, nullable=False)
    code = Column(String, nullable=False)
    city = Column(String, nullable=False)

    tenant_id = Column(
        Integer,
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )

    # Relationship with tenant
    tenant = relationship(
        "TenantDB",
        back_populates="branches",
    )

    # Accounts belonging to this branch
    accounts = relationship(
        "BankAccountDB",
        back_populates="branch",
    )

    # Users assigned to this branch
    users = relationship(
        "UserDB",
        back_populates="branch",
    )
