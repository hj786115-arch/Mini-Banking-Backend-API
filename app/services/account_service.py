import secrets  # Secure random generation ke liye (account number guess na ho sake)
from sqlalchemy.orm import Session

from app.models.account import BankAccountDB
from app.models.user import UserDB


# ==========================================================
# 1. UNIQUE ACCOUNT NUMBER GENERATE KARNA
# ==========================================================
def generate_account_number(db: Session) -> str:
    """
    12-digit ka unique account number banata hai ("10" + 10 random digits).
    Agar number pehle se DB mein mojood ho to dobara try karta hai.
    """
    while True:
        # 10 secure digits generate karo aur "10" prefix lagao
        acc_no = "10" + "".join(str(secrets.randbelow(10)) for _ in range(10))

        # Check karo yeh account number pehle se database mein hai ya nahi
        exists = (
            db.query(BankAccountDB)
            .filter(BankAccountDB.account_number == acc_no)
            .first()
        )
        if not exists:
            return acc_no  # Unique number mil gaya


# ==========================================================
# 2. NAYA BANK ACCOUNT BANANA
# ==========================================================
def create_account(
    db: Session,
    user: UserDB,
    account_type: str,
) -> BankAccountDB:
    """
    Naya bank account banata hai aur database mein save karta hai.
    - user_id: Jis user ka account hai
    - tenant_id: User ke tenant se link (Multi-tenant isolation ke liye)
    - balance: Shuru mein 0.00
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
    db.refresh(new_account)  # DB se ID waghera refresh karo
    return new_account


# ==========================================================
# 3. KISI USER KE SAARE ACCOUNTS LANA
# ==========================================================
def get_accounts_by_user(db: Session, user_id: int) -> list[BankAccountDB]:
    """Sirf us user ke accounts return karta hai jo us ke apne hain."""
    return db.query(BankAccountDB).filter(BankAccountDB.user_id == user_id).all()


# ==========================================================
# 4. KISI TENANT (BANK/BRANCH) KE SAARE ACCOUNTS LANA (Admin ke liye)
# ==========================================================
def get_accounts_by_tenant(db: Session, tenant_id: int) -> list[BankAccountDB]:
    """Us tenant ke andar mojood tamam accounts return karta hai."""
    return db.query(BankAccountDB).filter(BankAccountDB.tenant_id == tenant_id).all()


# ==========================================================
# 5. SINGLE ACCOUNT ID SE LANA
# ==========================================================
def get_account_by_id(db: Session, account_id: int) -> BankAccountDB | None:
    """Account ID se ek account dhondta hai. Agar na mile to None return karta hai."""
    return db.query(BankAccountDB).filter(BankAccountDB.id == account_id).first()
