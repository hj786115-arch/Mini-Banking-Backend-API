from sqlalchemy import (
    CheckConstraint,
    Column,
    Integer,
    String,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class TenantDB(Base):
    __tablename__ = "tenants"

    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_tenants_name_not_empty",
        ),
        CheckConstraint(
            "length(trim(code)) > 0",
            name="ck_tenants_code_not_empty",
        ),
    )

    id = Column(Integer, primary_key=True)

    name = Column(
        String,
        unique=True,
        index=True,
        nullable=False,
    )

    code = Column(
        String,
        unique=True,
        index=True,
        nullable=False,
    )

    # One tenant can have multiple users
    users = relationship(
        "UserDB",
        back_populates="tenant",
    )

    # One tenant can have multiple branches
    branches = relationship(
        "BranchDB",
        back_populates="tenant",
    )
