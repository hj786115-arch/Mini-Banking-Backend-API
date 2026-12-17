from sqlalchemy import (
    Boolean,
    Column,
    CheckConstraint,
    Integer,
    String,
    ForeignKey,
    DateTime,
    Index,
    func,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class AdminAuditLogDB(Base):
    __tablename__ = "admin_audit_logs"

    id = Column(Integer, primary_key=True)

    actor_user_id = Column(
        Integer,
        ForeignKey("users.id", name="fk_admin_audit_actor_user"),
        nullable=False,
    )

    target_user_id = Column(
        Integer,
        ForeignKey("users.id", name="fk_admin_audit_target_user"),
        nullable=True,
    )

    target_account_id = Column(
        Integer,
        ForeignKey(
            "bank_accounts.id",
            name="fk_admin_audit_target_account",
        ),
        nullable=True,
    )

    target_transaction_id = Column(
        Integer,
        ForeignKey(
            "transactions.id",
            name="fk_admin_audit_target_transaction",
        ),
        nullable=True,
    )

    target_branch_id = Column(
        Integer,
        ForeignKey(
            "branches.id",
            name="fk_admin_audit_target_branch",
        ),
        nullable=True,
    )

    tenant_id = Column(
        Integer,
        ForeignKey("tenants.id", name="fk_admin_audit_tenant"),
        nullable=False,
    )

    action = Column(String(50), nullable=False)

    old_role = Column(String(20), nullable=True)
    new_role = Column(String(20), nullable=True)

    old_is_frozen = Column(Boolean, nullable=True)
    new_is_frozen = Column(Boolean, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    actor = relationship(
        "UserDB",
        foreign_keys=[actor_user_id],
    )

    target = relationship(
        "UserDB",
        foreign_keys=[target_user_id],
    )

    tenant = relationship("TenantDB")

    __table_args__ = (
        CheckConstraint(
            "(target_user_id IS NOT NULL AND target_account_id IS NULL "
            "AND target_transaction_id IS NULL AND target_branch_id IS NULL) "
            "OR (target_user_id IS NULL AND target_account_id IS NOT NULL "
            "AND target_transaction_id IS NULL AND target_branch_id IS NULL) "
            "OR (target_user_id IS NULL AND target_account_id IS NULL "
            "AND target_transaction_id IS NOT NULL AND target_branch_id IS NULL) "
            "OR (target_user_id IS NULL AND target_account_id IS NULL "
            "AND target_transaction_id IS NULL AND target_branch_id IS NOT NULL)",
            name="ck_admin_audit_exactly_one_target",
        ),
        Index(
            "ix_admin_audit_tenant_created",
            "tenant_id",
            "created_at",
        ),
    )
