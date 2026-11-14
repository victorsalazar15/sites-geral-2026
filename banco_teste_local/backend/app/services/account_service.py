import secrets

from sqlalchemy.orm import Session

from app.models.account import Account


def _generate_account_number(db: Session) -> str:
    while True:
        candidate = "".join(secrets.choice("0123456789") for _ in range(10))
        exists = db.query(Account).filter(Account.account_number == candidate).first()
        if not exists:
            return candidate


def create_account_for_user(db: Session, user_id: int, referred_by_sub_admin_id: int | None = None) -> Account:
    account = Account(
        user_id=user_id,
        account_number=_generate_account_number(db),
        referred_by_sub_admin_id=referred_by_sub_admin_id,
    )
    db.add(account)
    db.flush()
    return account
