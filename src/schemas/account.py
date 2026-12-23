import re
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AccountCreate(BaseModel):
    currency: str = Field(default="USD", min_length=3, max_length=3, examples=["USD"])

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value: str) -> str:
        normalized = value.upper()
        if not re.fullmatch(r"[A-Z]{3}", normalized):
            raise ValueError("Currency must be a three-letter code")
        return normalized


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    balance: Decimal
    currency: str
    created_at: datetime
