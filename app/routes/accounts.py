from typing import Annotated, cast

from fastapi import APIRouter, HTTPException, Depends, Path
from sqlalchemy.orm import Session

# Security dependencies
from app.config.security import get_current_user, get_current_admin

# Database session dependency
from app.db.session import get_db

# User and account models
from app.models.user import UserDB
from app.models.account import BankAccountDB

# Schemas
from app.schemas.account import (
    AccountCreate,
    AccountResponse,
    AccountStatusUpdate,
)

# Account business logic
from app.services import account_service


router = APIRouter(prefix="/accounts", tags=["Accounts"])


# ==========================================================
# 1. POST /accounts/create -> Create a new account
# ==========================================================
@router.post("/create", response_model=AccountResponse, status_code=201)
def create_account(
    account_data: AccountCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    """
    Creates an account for the authenticated user.

    Tenant and branch are assigned by the backend
    using the authenticated user's database record.
    """

    existing_account = (
        db.query(BankAccountDB.id)
        .filter(
            BankAccountDB.user_id == current_user.id,
            BankAccountDB.account_type == account_data.account_type,
        )
        .first()
    )
    if existing_account is not None:
        raise HTTPException(
            status_code=400,
            detail="Maximum 1 account per type (Current/Savings) is allowed.",
        )

    try:
        return account_service.create_account(
            db=db,
            user=current_user,
            account_type=account_data.account_type,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to create account. Please try again.",
        ) from exc


# ==========================================================
# 2. GET /accounts/me -> View your own accounts
# ==========================================================
# This must come before /{account_id}.
@router.get("/me", response_model=list[AccountResponse])
def get_my_accounts(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    """
    Returns only accounts belonging to the logged-in user.
    """

    if current_user.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="User is not assigned to a valid tenant",
        )

    return account_service.get_accounts_by_user(
        db=db,
        user_id=cast(int, current_user.id),
        tenant_id=cast(int, current_user.tenant_id),
    )


# ==========================================================
# 3. GET /accounts/all -> Admin views accounts in their tenant
# ==========================================================
# This must come before /{account_id}.
@router.get("/all", response_model=list[AccountResponse])
def get_all_tenant_accounts(
    db: Annotated[Session, Depends(get_db)],
    current_admin: Annotated[UserDB, Depends(get_current_admin)],
):
    """
    Admin can view accounts across all branches
    belonging to their own tenant.
    """

    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    return account_service.get_accounts_by_tenant(
        db=db,
        tenant_id=cast(int, current_admin.tenant_id),
    )


# ==========================================================
# 4. GET /accounts/{account_id} -> View a specific account
# ==========================================================
@router.get("/{account_id}", response_model=AccountResponse)
def get_account_by_id(
    account_id: Annotated[int, Path(gt=0)],
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[UserDB, Depends(get_current_user)],
):
    """
    A normal user can view only their own account.

    An admin can view accounts belonging to their tenant.
    """

    account = account_service.get_account_by_id(
        db=db,
        account_id=account_id,
    )

    # Account does not exist
    if account is None:
        raise HTTPException(
            status_code=404,
            detail="Account not found",
        )

    account_tenant_id = cast(int, account.tenant_id)
    account_user_id = cast(int, account.user_id)

    current_tenant_id = current_user.tenant_id
    current_user_id = cast(int, current_user.id)

    # Verify account belongs to the same tenant
    is_same_tenant = current_tenant_id is not None and account_tenant_id == cast(
        int, current_tenant_id
    )

    # Normal user can view only their own account
    is_owner = account_user_id == current_user_id and is_same_tenant

    # Admin can view accounts across branches
    # but only within their own tenant
    is_same_tenant_admin = (
        cast(str, getattr(current_user, "role")) == "admin"
        and is_same_tenant
    )

    # Deny access if neither condition is satisfied
    if not is_owner and not is_same_tenant_admin:
        # 404 avoids revealing another customer's account existence
        raise HTTPException(
            status_code=404,
            detail="Account not found",
        )

    return account


@router.patch("/{account_id}/status", response_model=AccountResponse)
def update_account_status(
    account_id: Annotated[int, Path(gt=0)],
    status_data: AccountStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_admin: Annotated[UserDB, Depends(get_current_admin)],
):
    if current_admin.tenant_id is None:
        raise HTTPException(
            status_code=403,
            detail="Admin is not assigned to a valid tenant",
        )

    try:
        account = account_service.set_account_frozen(
            db=db,
            account_id=account_id,
            tenant_id=cast(int, current_admin.tenant_id),
            actor_user_id=cast(int, current_admin.id),
            is_frozen=status_data.is_frozen,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to update account status",
        ) from exc

    if account is None:
        raise HTTPException(
            status_code=404,
            detail="Account not found",
        )

    return account
