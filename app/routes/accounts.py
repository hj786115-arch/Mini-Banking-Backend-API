from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List, cast

# Security dependencies (extract the current user/admin from the JWT token)
from app.config.security import get_current_user, get_current_admin

# Database session dependency
from app.db.session import get_db

# User model (for type hints)
from app.models.user import UserDB

# Schemas (request/response validation)
from app.schemas.account import AccountCreate, AccountResponse

# All account business logic will come from the service
from app.services import account_service

router = APIRouter(prefix="/accounts", tags=["Accounts"])


# ==========================================================
# 1. POST /accounts/create -> Create a new account
# ==========================================================
@router.post("/create", response_model=AccountResponse, status_code=201)
def create_account(
    account_data: AccountCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),  # Login is required
):
    # Call the service: account-number generation and database save happen there
    return account_service.create_account(
        db=db,
        user=current_user,
        account_type=account_data.account_type,
    )


# ==========================================================
# 2. GET /accounts/me -> View your accounts
# (This must come before /{account_id}; otherwise, "me" will be treated as an ID)
# ==========================================================
@router.get("/me", response_model=List[AccountResponse])
def get_my_accounts(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    # Accounts belonging only to the logged-in user
    return account_service.get_accounts_by_user(db, cast(int, current_user.id))


# ==========================================================
# 3. GET /accounts/all -> Admin views all accounts in their tenant
# (This should also come before /{account_id})
# ==========================================================
@router.get("/all", response_model=List[AccountResponse])
def get_all_tenant_accounts(
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),  # Admin access only
):
    # All accounts within the admin's tenant
    return account_service.get_accounts_by_tenant(
        db, cast(int, current_admin.tenant_id)
    )


# ==========================================================
# 4. GET /accounts/{account_id} -> View a specific account
# ==========================================================
@router.get("/{account_id}", response_model=AccountResponse)
def get_account_by_id(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    # Find the account through the service
    account = account_service.get_account_by_id(db, account_id)

    # Return 404 if the account does not exist
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Authorization check: does this account belong to the user?
    is_owner = bool(account.user_id == current_user.id)

    # Or is the user an admin for the account's tenant?
    is_same_tenant_admin = bool(
        current_user.role == "admin" and account.tenant_id == current_user.tenant_id
    )

    # If neither condition is met, return 403 Forbidden
    if not is_owner and not is_same_tenant_admin:
        raise HTTPException(
            status_code=403, detail="Not authorized to view this account"
        )

    return account
