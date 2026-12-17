from typing import Literal, cast

from fastapi import APIRouter, Body, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session

from app.config.security import get_current_admin
from app.db.session import get_db
from app.models.user import UserDB
from app.schemas.admin import (
    AdminAuditLogResponse,
    AdminRoleChangeRequest,
    AdminRoleChangeResponse,
    AdminUserResponse,
)
from app.schemas.branch import (
    BranchCreateRequest,
    BranchResponse,
    BranchUpdateRequest,
)
from app.services import admin_service, branch_service


router = APIRouter(
    prefix="/admin",
    tags=["Admin Management"],
)


# ==========================================================
# 1. GET /admin/users
# ==========================================================
@router.get(
    "/users",
    response_model=list[AdminUserResponse],
)
def get_all_users(
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """
    Admin can view users across all branches
    belonging to their own tenant.
    """

    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    return admin_service.get_tenant_users(
        db=db,
        tenant_id=cast(int, current_admin.tenant_id),
        limit=limit,
        offset=offset,
    )


@router.get(
    "/branches",
    response_model=list[BranchResponse],
)
def get_tenant_branches(
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """Return branches belonging only to the current admin's tenant."""
    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    return branch_service.get_branches(
        db=db,
        tenant_id=cast(int, current_admin.tenant_id),
        limit=limit,
        offset=offset,
    )


@router.post(
    "/branches",
    response_model=BranchResponse,
    status_code=201,
)
def create_tenant_branch(
    request: BranchCreateRequest,
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
):
    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    try:
        return branch_service.create_tenant_branch(
            db=db,
            tenant_id=cast(int, current_admin.tenant_id),
            actor_user_id=cast(int, current_admin.id),
            name=request.name,
            code=request.code,
            city=request.city,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to create branch",
        ) from exc


@router.patch(
    "/branches/{branch_id}",
    response_model=BranchResponse,
)
def update_tenant_branch(
    branch_id: int = Path(..., gt=0),
    request: BranchUpdateRequest = Body(...),
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
):
    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    try:
        branch = branch_service.update_tenant_branch(
            db=db,
            branch_id=branch_id,
            tenant_id=cast(int, current_admin.tenant_id),
            actor_user_id=cast(int, current_admin.id),
            name=request.name,
            code=request.code,
            city=request.city,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to update branch",
        ) from exc

    if branch is None:
        raise HTTPException(
            status_code=404,
            detail="Branch not found",
        )
    return branch


# ==========================================================
# 2. PATCH /admin/users/{user_id}/role
# ==========================================================
@router.patch(
    "/users/{user_id}/role",
    response_model=AdminRoleChangeResponse,
)
def change_user_role(
    user_id: int = Path(..., gt=0),
    request: AdminRoleChangeRequest = Body(...),
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
):
    """
    Promotes a verified user or demotes an existing admin.
    """

    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    updated_user = admin_service.change_user_role(
        db=db,
        actor_user_id=cast(int, current_admin.id),
        tenant_id=cast(int, current_admin.tenant_id),
        target_user_id=user_id,
        current_password=request.current_password.get_secret_value(),
        new_role=request.new_role,
    )

    return AdminRoleChangeResponse(
        message=f"User role successfully changed to {updated_user.role}",
        user_id=cast(int, updated_user.id),
        role=cast(Literal["user", "admin"], updated_user.role),
    )


# ==========================================================
# 3. GET /admin/audit-logs
# ==========================================================
@router.get(
    "/audit-logs",
    response_model=list[AdminAuditLogResponse],
)
def get_admin_audit_logs(
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """
    Returns administrative action history
    belonging to the current admin's tenant.
    """

    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    return admin_service.get_tenant_audit_logs(
        db=db,
        tenant_id=cast(int, current_admin.tenant_id),
        limit=limit,
        offset=offset,
    )
