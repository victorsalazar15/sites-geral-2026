from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.transaction import Transaction, TransactionType
from app.models.user import User
from app.schemas.transaction import TransactionOut, TransferRequest
from app.services.transfer_service import InsufficientFundsError, transfer

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _to_transaction_out(transaction: Transaction, viewer_account_id: int) -> TransactionOut:
    if transaction.type == TransactionType.ADMIN_ADJUSTMENT:
        counterparty_name = settings.admin_username
    elif transaction.to_account_id is None:
        counterparty_name = transaction.external_recipient_name or transaction.external_key or "Pix externo"
    elif transaction.to_account_id == viewer_account_id:
        counterparty_name = transaction.from_account.owner_name if transaction.from_account_id else "Depósito"
    else:
        counterparty_name = transaction.to_account.owner_name

    return TransactionOut(
        id=transaction.id,
        from_account_id=transaction.from_account_id,
        to_account_id=transaction.to_account_id,
        amount=transaction.amount,
        type=transaction.type,
        description=transaction.description,
        created_at=transaction.created_at,
        counterparty_name=counterparty_name,
    )


@router.post("/transfer", response_model=TransactionOut)
def create_transfer(
    payload: TransferRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        transaction = transfer(
            db,
            current_user.account,
            payload.to_account_number,
            payload.amount,
            payload.description,
            payload.recipient_name,
        )
        return _to_transaction_out(transaction, current_user.account.id)
    except InsufficientFundsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/me", response_model=list[TransactionOut])
def get_my_transactions(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account_id = current_user.account.id
    transactions = (
        db.query(Transaction)
        .filter(or_(Transaction.from_account_id == account_id, Transaction.to_account_id == account_id))
        .order_by(Transaction.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [_to_transaction_out(transaction, account_id) for transaction in transactions]
