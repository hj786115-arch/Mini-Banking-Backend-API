from typing import cast

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.admin_audit import AdminAuditLogDB
from app.models.branch import BranchDB


def _branch_conflict_exists(
    db: Session,
    tenant_id: int,
    name: str | None,
    code: str | None,
    exclude_branch_id: int | None = None,
) -> bool:
    conditions = []
    if name is not None:
        conditions.append(BranchDB.name == name)
    if code is not None:
        conditions.append(BranchDB.code == code)
    if not conditions:
        return False

    query = db.query(BranchDB.id).filter(
        BranchDB.tenant_id == tenant_id,
        or_(*conditions),
    )
    if exclude_branch_id is not None:
        query = query.filter(BranchDB.id != exclude_branch_id)
    return query.first() is not None


# ==========================================================
# 1. GET AVAILABLE BANK BRANCHES
# ==========================================================
def get_branches(
    db: Session,
    tenant_id: int,
    limit: int | None = None,
    offset: int = 0,
) -> list[BranchDB]:
    """
    Returns branches belonging to the specified bank tenant.
    """

    query = (
        db.query(BranchDB)
        .filter(BranchDB.tenant_id == tenant_id)
        .order_by(BranchDB.id.asc())
    )
    if limit is not None:
        query = query.limit(limit)

    branches = cast(list[BranchDB], query.offset(offset).all())

    return branches


def create_tenant_branch(
    db: Session,
    tenant_id: int,
    actor_user_id: int,
    name: str,
    code: str,
    city: str,
) -> BranchDB:
    try:
        branch = BranchDB(
            name=name,
            code=code,
            city=city,
            tenant_id=tenant_id,
        )
        db.add(branch)
        db.flush()
        db.add(
            AdminAuditLogDB(
                actor_user_id=actor_user_id,
                target_branch_id=cast(int, branch.id),
                tenant_id=tenant_id,
                action="create_branch",
            )
        )
        db.commit()
        return branch
    except IntegrityError as exc:
        db.rollback()
        if _branch_conflict_exists(db, tenant_id, name, code):
            raise ValueError(
                "A branch with this name or code already exists in the tenant"
            ) from exc
        raise RuntimeError("Unable to create branch") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise RuntimeError("Unable to create branch") from exc


def update_tenant_branch(
    db: Session,
    branch_id: int,
    tenant_id: int,
    actor_user_id: int,
    name: str | None = None,
    code: str | None = None,
    city: str | None = None,
) -> BranchDB | None:
    try:
        branch = cast(
            BranchDB | None,
            db.query(BranchDB)
            .filter(
                BranchDB.id == branch_id,
                BranchDB.tenant_id == tenant_id,
            )
            .with_for_update()
            .first(),
        )
        if branch is None:
            db.rollback()
            return None

        updates = {
            "name": name,
            "code": code,
            "city": city,
        }
        changed = False
        for field, value in updates.items():
            if value is not None and value != getattr(branch, field):
                setattr(branch, field, value)
                changed = True

        if not changed:
            db.commit()
            return branch

        db.add(
            AdminAuditLogDB(
                actor_user_id=actor_user_id,
                target_branch_id=branch_id,
                tenant_id=tenant_id,
                action="update_branch",
            )
        )
        db.commit()
        return branch
    except IntegrityError as exc:
        db.rollback()
        if _branch_conflict_exists(
            db,
            tenant_id,
            name,
            code,
            exclude_branch_id=branch_id,
        ):
            raise ValueError(
                "A branch with this name or code already exists in the tenant"
            ) from exc
        raise RuntimeError("Unable to update branch") from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise RuntimeError("Unable to update branch") from exc
