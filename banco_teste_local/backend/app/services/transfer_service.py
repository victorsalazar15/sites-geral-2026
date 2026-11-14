from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.transaction import Transaction, TransactionType


class InsufficientFundsError(Exception):
    pass


def transfer(
    db: Session,
    from_account: Account,
    to_account_number: str,
    amount: Decimal,
    description: str | None,
    recipient_name: str | None = None,
) -> Transaction:
    if to_account_number == from_account.account_number:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Não é possível transferir para a própria conta")

    # Lock both rows for the duration of the transaction to keep the balance update atomic.
    # A key that doesn't match any account here is treated like a real Pix to an external
    # bank: the money still leaves the sender's balance, there's just no local account to
    # credit — we keep the typed key so the extrato can still show where it was sent.
    to_account = (
        db.query(Account)
        .filter(Account.account_number == to_account_number)
        .with_for_update()
        .first()
    )

    source = db.query(Account).filter(Account.id == from_account.id).with_for_update().first()
    if source.balance < amount:
        raise InsufficientFundsError("Saldo insuficiente")

    source.balance -= amount
    if to_account is not None:
        to_account.balance += amount

    transaction = Transaction(
        from_account_id=source.id,
        to_account_id=to_account.id if to_account is not None else None,
        amount=amount,
        type=TransactionType.TRANSFER,
        description=description,
        external_key=None if to_account is not None else to_account_number,
        external_recipient_name=None if to_account is not None else recipient_name,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction
