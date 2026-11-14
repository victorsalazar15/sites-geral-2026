from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.transaction import Transaction, TransactionType


class AccountNotFoundError(Exception):
    pass


class InvalidAdjustmentError(Exception):
    pass


def list_accounts(db: Session, referred_by_sub_admin_id: int | None = None) -> list[Account]:
    query = db.query(Account).order_by(Account.created_at)
    if referred_by_sub_admin_id is not None:
        query = query.filter(Account.referred_by_sub_admin_id == referred_by_sub_admin_id)
    return query.all()


def get_account_owned_by_sub_admin(db: Session, account_number: str, sub_admin_id: int) -> Account:
    account = db.query(Account).filter(Account.account_number == account_number).first()
    # Same not-found error/message whether the account doesn't exist or just isn't theirs —
    # a sub-admin shouldn't be able to tell the difference between the two.
    if account is None or account.referred_by_sub_admin_id != sub_admin_id:
        raise AccountNotFoundError(f"Conta {account_number} não encontrada")
    return account


def adjust_balance(db: Session, account_number: str, amount: Decimal, reason: str | None) -> Transaction:
    account = db.query(Account).filter(Account.account_number == account_number).with_for_update().first()
    if account is None:
        raise AccountNotFoundError(f"Conta {account_number} não encontrada")

    if amount == 0:
        raise InvalidAdjustmentError("O valor do ajuste não pode ser zero")
    if account.balance + amount < 0:
        raise InvalidAdjustmentError("O ajuste deixaria o saldo negativo")

    account.balance += amount

    transaction = Transaction(
        from_account_id=None,
        to_account_id=account.id,
        amount=amount,
        type=TransactionType.ADMIN_ADJUSTMENT,
        description=reason or "Ajuste administrativo",
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction
