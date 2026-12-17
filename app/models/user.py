from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class UserDB(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'admin')",
            name="ck_users_valid_role",
        ),
    )

    id = Column(Integer, primary_key=True)

    name = Column(
        String,
        index=True,
        nullable=False,
    )

    email = Column(
        String,
        unique=True,
        index=True,
        nullable=False,
    )

    hashed_password = Column(
        String,
        nullable=False,
    )

    role = Column(
        String,
        nullable=False,
        default="user",
        server_default=text("'user'"),
    )

    is_verified = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    tenant_id = Column(
        Integer,
        ForeignKey("tenants.id"),
        nullable=False,
    )

    # User's assigned branch
    branch_id = Column(
        Integer,
        ForeignKey("branches.id"),
        nullable=True,
        index=True,
    )

    # Relationship with tenant
    tenant = relationship(
        "TenantDB",
        back_populates="users",
    )

    # Relationship with accounts
    accounts = relationship(
        "BankAccountDB",
        back_populates="owner",
    )

    # Relationship with branch
    branch = relationship(
        "BranchDB",
        back_populates="users",
    )
