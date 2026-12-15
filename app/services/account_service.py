import secrets  # Secure random generation makes account numbers difficult to guess
from sqlalchemy.orm import Session

from app.models.account import BankAccountDB
from app.models.user import UserDB


# ==========================================================
# 1. GENERATE A UNIQUE ACCOUNT NUMBER
# ==========================================================
def generate_account_number(db: Session) -> str:
    """
    Generates a 12-digit unique account number ("10" plus 10 random digits).
    Retries if the number already exists in the database.
    """
    while True:
        # Generate 10 secure digits and prepend "10"
        acc_no = "10" + "".join(str(secrets.randbelow(10)) for _ in range(10))

        # Check whether the account number already exists in the database
        exists = (
            db.query(BankAccountDB)
            .filter(BankAccountDB.account_number == acc_no)
            .first()
        )
        if not exists:
            return acc_no  # Unique number found


# ==========================================================
# 2. CREATE A NEW BANK ACCOUNT
# ==========================================================
def create_account(
    db: Session,
    user: UserDB,
    account_type: str,
) -> BankAccountDB:
    """
    Creates a new bank account and saves it to the database.
    - user_id: The owner of the account
    - tenant_id: Links the account to the user's tenant for multi-tenant isolation
    - balance: Initial balance is 0.00
    """
    new_account = BankAccountDB(
        account_number=generate_account_number(db),
        account_type=account_type,
        balance=0.00,
        user_id=user.id,
        tenant_id=user.tenant_id,
    )

    db.add(new_account)
    db.commit()
    db.refresh(new_account)  # Reload the account ID and other generated fields
    return new_account


# ==========================================================
# 3. GET ALL ACCOUNTS FOR A USER
# ==========================================================
def get_accounts_by_user(db: Session, user_id: int) -> list[BankAccountDB]:
    """Returns only the accounts owned by the specified user."""
    return db.query(BankAccountDB).filter(BankAccountDB.user_id == user_id).all()


# ==========================================================
# 4. GET ALL ACCOUNTS FOR A TENANT (BANK/BRANCH) - ADMIN ONLY
# ==========================================================
def get_accounts_by_tenant(db: Session, tenant_id: int) -> list[BankAccountDB]:
    """Returns all accounts that belong to the specified tenant."""
    return db.query(BankAccountDB).filter(BankAccountDB.tenant_id == tenant_id).all()


# ==========================================================
# 5. GET A SINGLE ACCOUNT BY ID
# ==========================================================
def get_account_by_id(db: Session, account_id: int) -> BankAccountDB | None:
    """Finds an account by ID and returns None if it does not exist."""
    return db.query(BankAccountDB).filter(BankAccountDB.id == account_id).first()
