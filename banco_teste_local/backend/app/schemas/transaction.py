from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.transaction import TransactionType


class TransferRequest(BaseModel):
    to_account_number: str
    amount: Decimal = Field(gt=0)
    description: str | None = None
    recipient_name: str | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_account_id: int | None
    to_account_id: int | None
    amount: Decimal
    type: TransactionType
    description: str | None
    created_at: datetime
    counterparty_name: str
