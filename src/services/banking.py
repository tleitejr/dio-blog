from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.account import Account
from src.models.transaction import Transaction, TransactionType
from src.models.user import User


async def create_account(session: AsyncSession, user: User, currency: str) -> Account:
    account = Account(user_id=user.id, currency=currency, balance=Decimal("0.00"))
    session.add(account)
    await session.commit()
    await session.refresh(account)
    return account


async def owned_account(session: AsyncSession, user: User, account_id: UUID, *, lock: bool = False) -> Account:
    statement = select(Account).where(Account.id == account_id, Account.user_id == user.id)
    if lock:
        statement = statement.with_for_update()
    account = await session.scalar(statement)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")
    return account


async def create_transaction(
    session: AsyncSession,
    user: User,
    account_id: UUID,
    transaction_type: str,
    amount: Decimal,
) -> Transaction:
    try:
        account = await owned_account(session, user, account_id, lock=True)
        current_balance = account.balance
        if transaction_type == TransactionType.WITHDRAW.value:
            if current_balance < amount:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Insufficient funds.")
            new_balance = current_balance - amount
            kind = TransactionType.WITHDRAW
        else:
            new_balance = current_balance + amount
            kind = TransactionType.DEPOSIT

        account.balance = new_balance
        entry = Transaction(account_id=account.id, type=kind, amount=amount, balance_after=new_balance)
        session.add(entry)
        await session.commit()
        await session.refresh(entry)
        return entry
    except Exception:
        await session.rollback()
        raise


async def list_transactions(
    session: AsyncSession,
    user: User,
    account_id: UUID,
    limit: int,
    offset: int,
) -> list[Transaction]:
    await owned_account(session, user, account_id)
    result = await session.scalars(
        select(Transaction)
        .where(Transaction.account_id == account_id)
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.all())