import random
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models.user import UserDB
from app.models.account import BankAccountDB
from app.schemas.account import AccountCreate, AccountResponse

router = APIRouter(prefix="/users", tags=["Accounts"])


def get_user_or_404(user_id: int, db: Session = Depends(get_db)) -> UserDB:
    user = db.query(UserDB).filter_by(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def generate_account_number(db: Session) -> str:
    while True:
        acc_no = "10" + "".join(str(random.randint(0, 9)) for _ in range(10))
        exists = db.query(BankAccountDB).filter_by(account_number=acc_no).first()
        if not exists:
            return acc_no


@router.post("/{user_id}/accounts", response_model=AccountResponse, status_code=201)
def create_account(
    account_data: AccountCreate,
    user: UserDB = Depends(get_user_or_404),
    db: Session = Depends(get_db),
):
    new_account = BankAccountDB(
        account_number=generate_account_number(db),
        account_type=account_data.account_type,
        balance=account_data.initial_deposit,
        user_id=user.id,
    )
    db.add(new_account)
    db.commit()
    db.refresh(new_account)
    return new_account


@router.get("/{user_id}/accounts", response_model=list[AccountResponse])
def get_user_accounts(
    user: UserDB = Depends(get_user_or_404), db: Session = Depends(get_db)
):
    return db.query(BankAccountDB).filter(BankAccountDB.user_id == user.id).all()
