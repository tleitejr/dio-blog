from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.models.transaction import TransactionType

PositiveMoney = Annotated[Decimal, Field(gt=Decimal("0"), max_digits=18, decimal_places=2)]


class MoneyOperation(BaseModel):
    amount: PositiveMoney = Field(examples=["25.50"])


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: UUID
    type: TransactionType
    amount: Decimal
    balance_after: Decimal
    created_at: datetime
