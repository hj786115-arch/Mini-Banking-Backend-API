from typing import cast

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config.security import verify_password
from app.models.admin_audit import AdminAuditLogDB
from app.models.tenant import TenantDB
from app.models.user import UserDB


# ==========================================================
# 1. GET ALL TENANT USERS
# ==========================================================
def get_tenant_users(
    db: Session,
    tenant_id: int,
    limit: int = 50,
    offset: int = 0,
) -> list[UserDB]:

    return (
        db.query(UserDB)
        .filter(UserDB.tenant_id == tenant_id)
        .order_by(UserDB.id.asc())
        .limit(limit)
        .offset(offset)
        .all()
    )


# ==========================================================
# 2. CHANGE USER ROLE
# ==========================================================
def change_user_role(
    db: Session,
    actor_user_id: int,
    tenant_id: int,
    target_user_id: int,
    current_password: str,
    new_role: str,
) -> UserDB:
    """
    Promotes a verified user to admin or demotes
    an existing admin to user.

    Role update and audit record are committed atomically.
    """

    try:
        # --------------------------------------------------
        # 1. Validate requested role
        # --------------------------------------------------
        if new_role not in ("user", "admin"):
            raise HTTPException(
                status_code=400,
                detail="Invalid role",
            )

        # --------------------------------------------------
        # 2. Lock tenant row to serialize role changes
        # --------------------------------------------------
        tenant = (
            db.query(TenantDB)
            .filter(TenantDB.id == tenant_id)
            .with_for_update()
            .populate_existing()
            .first()
        )

        if tenant is None:
            raise HTTPException(
                status_code=403,
                detail="Invalid tenant",
            )

        # --------------------------------------------------
        # 3. Verify acting admin from database
        # --------------------------------------------------
        actor = (
            db.query(UserDB)
            .filter(
                UserDB.id == actor_user_id,
                UserDB.tenant_id == tenant_id,
            )
            .with_for_update()
            .populate_existing()
            .first()
        )

        if actor is None or cast(str, actor.role) != "admin":
            raise HTTPException(
                status_code=403,
                detail="Admin privileges required",
            )

        if not cast(bool, actor.is_verified):
            raise HTTPException(
                status_code=403,
                detail="Admin account is not verified",
            )

        # --------------------------------------------------
        # 4. Verify admin's current password
        # --------------------------------------------------
        if not verify_password(
            current_password,
            cast(str, actor.hashed_password),
        ):
            raise HTTPException(
                status_code=403,
                detail="Current password is incorrect",
            )

        # --------------------------------------------------
        # 5. Prevent changing own role
        # --------------------------------------------------
        if cast(int, actor.id) == target_user_id:
            raise HTTPException(
                status_code=400,
                detail="You cannot change your own role",
            )

        # --------------------------------------------------
        # 6. Find target user in same tenant
        # --------------------------------------------------
        target_user = (
            db.query(UserDB)
            .filter(
                UserDB.id == target_user_id,
                UserDB.tenant_id == tenant_id,
            )
            .with_for_update()
            .populate_existing()
            .first()
        )

        if target_user is None:
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        if cast(str, target_user.role) not in ("user", "admin"):
            raise HTTPException(
                status_code=409,
                detail="Unsupported existing user role",
            )

        # --------------------------------------------------
        # 7. Prevent unnecessary role changes
        # --------------------------------------------------
        if cast(str, target_user.role) == new_role:
            raise HTTPException(
                status_code=409,
                detail=f"User already has the {new_role} role",
            )

        # --------------------------------------------------
        # 8. Only verified users can become admins
        # --------------------------------------------------
        if new_role == "admin" and not cast(
            bool,
            target_user.is_verified,
        ):
            raise HTTPException(
                status_code=409,
                detail="Only verified users can become admins",
            )

        # --------------------------------------------------
        # 9. Protect the last remaining admin
        # --------------------------------------------------
        if new_role == "user":
            admin_count = (
                db.query(func.count(UserDB.id))
                .filter(
                    UserDB.tenant_id == tenant_id,
                    UserDB.role == "admin",
                )
                .scalar()
            )

            if admin_count is None or admin_count <= 1:
                raise HTTPException(
                    status_code=409,
                    detail="The last admin cannot be demoted",
                )

        # --------------------------------------------------
        # 10. Save old role
        # --------------------------------------------------
        old_role = cast(str, target_user.role)

        # --------------------------------------------------
        # 11. Update target user's role
        # --------------------------------------------------
        setattr(target_user, "role", new_role)

        # --------------------------------------------------
        # 12. Create audit record
        # --------------------------------------------------
        audit_log = AdminAuditLogDB(
            actor_user_id=cast(int, actor.id),
            target_user_id=cast(int, target_user.id),
            tenant_id=tenant_id,
            action=("promote_to_admin" if new_role == "admin" else "demote_to_user"),
            old_role=old_role,
            new_role=new_role,
        )

        db.add(audit_log)

        # --------------------------------------------------
        # 13. Commit both changes together
        # --------------------------------------------------
        db.commit()
        db.refresh(target_user)

        return target_user

    except Exception:
        db.rollback()
        raise


# ==========================================================
# 3. GET ADMIN AUDIT LOGS
# ==========================================================
def get_tenant_audit_logs(
    db: Session,
    tenant_id: int,
    limit: int = 50,
    offset: int = 0,
) -> list[AdminAuditLogDB]:

    return (
        db.query(AdminAuditLogDB)
        .filter(AdminAuditLogDB.tenant_id == tenant_id)
        .order_by(
            AdminAuditLogDB.created_at.desc(),
            AdminAuditLogDB.id.desc(),
        )
        .limit(limit)
        .offset(offset)
        .all()
    )
