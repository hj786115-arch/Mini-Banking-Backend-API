import random
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List

from app.config.security import get_current_user, get_current_admin
from app.db.session import get_db
from app.models.user import UserDB
from app.models.account import BankAccountDB
from app.schemas.account import AccountCreate, AccountResponse
from app.config.security import (
    get_current_user,
)  # <--- JWT Token se user nikalne ke liye

router = APIRouter(prefix="/accounts", tags=["Accounts"])


# Account Number Generate karne ka helper
def generate_account_number(db: Session) -> str:
    while True:
        acc_no = "10" + "".join(str(random.randint(0, 9)) for _ in range(10))
        exists = (
            db.query(BankAccountDB)
            .filter(BankAccountDB.account_number == acc_no)
            .first()
        )
        if not exists:
            return acc_no


# 1. POST /accounts/create
@router.post("/create", response_model=AccountResponse, status_code=201)
def create_account(
    account_data: AccountCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),  # Token check
):
    new_account = BankAccountDB(
        account_number=generate_account_number(db),
        account_type=account_data.account_type,
        balance=0.00,
        user_id=current_user.id,
        tenant_id=current_user.tenant_id,  # Tenant isolation
    )
    db.add(new_account)
    db.commit()
    db.refresh(new_account)
    return new_account


# 2. GET /accounts/me
@router.get("/me", response_model=List[AccountResponse])
def get_my_accounts(
    db: Session = Depends(get_db), current_user: UserDB = Depends(get_current_user)
):
    accounts = (
        db.query(BankAccountDB).filter(BankAccountDB.user_id == current_user.id).all()
    )
    return accounts


# 4. GET /accounts/All
@router.get("/all", response_model=List[AccountResponse])
def get_all_tenant_accounts(
    db: Session = Depends(get_db),
    current_admin: UserDB = Depends(get_current_admin),
):
    return (
        db.query(BankAccountDB)
        .filter(BankAccountDB.tenant_id == current_admin.tenant_id)
        .all()
    )


# 4. GET /accounts/{account_id}
@router.get("/{account_id}", response_model=AccountResponse)
def get_account_by_id(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    account = db.query(BankAccountDB).filter(BankAccountDB.id == account_id).first()

    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    is_owner = bool(account.user_id == current_user.id)
    is_same_tenant_admin = bool(
        current_user.role == "admin" and account.tenant_id == current_user.tenant_id
    )

    if not is_owner and not is_same_tenant_admin:
        raise HTTPException(
            status_code=403, detail="Not authorized to view this account"
        )

    return account
