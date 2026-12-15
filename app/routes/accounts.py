from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List, cast

# Security dependencies (JWT token se current user/admin nikalne ke liye)
from app.config.security import get_current_user, get_current_admin

# Database session dependency
from app.db.session import get_db

# User model (type hint ke liye)
from app.models.user import UserDB

# Schemas (request/response validation)
from app.schemas.account import AccountCreate, AccountResponse

# Account ka sara business logic service se aayega
from app.services import account_service

router = APIRouter(prefix="/accounts", tags=["Accounts"])


# ==========================================================
# 1. POST /accounts/create -> Naya account banao
# ==========================================================
@router.post("/create", response_model=AccountResponse, status_code=201)
def create_account(
    account_data: AccountCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),  # Login hona zaroori hai
):
    # Service ko call karo: account number generate + DB save sab wahan hoga
    return account_service.create_account(
        db=db,
        user=current_user,
        account_type=account_data.account_type,
    )


# ==========================================================
# 2. GET /accounts/me -> Apne accounts dekho
# (Yeh /{account_id} se PEHLE hona zaroori hai, warna "me" ko ID samajh lega)
# ==========================================================
@router.get("/me", response_model=List[AccountResponse])
def get_my_accounts(
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    # Sirf logged-in user ke apne accounts
    return account_service.get_accounts_by_user(db, cast(int, current_user.id))


# ==========================================================
# 3. GET /accounts/all -> Admin apne tenant ke tamam accounts dekhe
# (Yeh bhi /{account_id} se PEHLE hona chahiye)
# ==========================================================
@router.get("/all", response_model=List[AccountResponse])
def get_all_tenant_accounts(
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),  # Sirf admin allowed
):
    # Admin ke tenant ke andar ke saare accounts
    return account_service.get_accounts_by_tenant(
        db, cast(int, current_admin.tenant_id)
    )


# ==========================================================
# 4. GET /accounts/{account_id} -> Ek specific account dekho
# ==========================================================
@router.get("/{account_id}", response_model=AccountResponse)
def get_account_by_id(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    # Service se account dhundo
    account = account_service.get_account_by_id(db, account_id)

    # Agar account mojood nahi to 404
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    # Authorization check: kya yeh account user ka khud ka hai?
    is_owner = bool(account.user_id == current_user.id)

    # Ya phir user admin hai aur account usi tenant ka hai?
    is_same_tenant_admin = bool(
        current_user.role == "admin" and account.tenant_id == current_user.tenant_id
    )

    # Agar dono mein se koi bhi nahi to 403 Forbidden
    if not is_owner and not is_same_tenant_admin:
        raise HTTPException(
            status_code=403, detail="Not authorized to view this account"
        )

    return account
