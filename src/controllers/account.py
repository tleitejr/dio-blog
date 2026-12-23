from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_session
from src.models.account import Account
from src.schemas.account import AccountCreate, AccountRead
from src.schemas.transaction import MoneyOperation, TransactionRead
from src.security import CurrentUser
from src.services.banking import create_account, create_transaction, list_transactions

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED, summary="Create a current account")
async def post_account(
    payload: AccountCreate,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Create an account owned by the authenticated user, with a zero balance."""
    return await create_account(session, user, payload.currency)


@router.get("", response_model=list[AccountRead], summary="List the current user's accounts")
async def get_accounts(
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    result = await session.scalars(
        select(Account).where(Account.user_id == user.id).order_by(Account.created_at.desc()).limit(limit).offset(offset)
    )
    return result.all()


@router.get("/{account_id}", response_model=AccountRead, summary="Get an owned account")
async def get_account(
    account_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    account = await session.scalar(select(Account).where(Account.id == account_id, Account.user_id == user.id))
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")
    return account


@router.post(
    "/{account_id}/deposits",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Deposit money",
    responses={404: {"description": "Account not found."}, 422: {"description": "Invalid amount."}},
)
async def post_deposit(
    account_id: UUID,
    payload: MoneyOperation,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Atomically increase the balance and append an immutable deposit record."""
    return await create_transaction(session, user, account_id, "deposit", payload.amount)


@router.post(
    "/{account_id}/withdrawals",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Withdraw money",
    responses={404: {"description": "Account not found."}, 409: {"description": "Insufficient funds."}},
)
async def post_withdrawal(
    account_id: UUID,
    payload: MoneyOperation,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
):
    """Withdraw only when sufficient funds remain, atomically recording the operation."""
    return await create_transaction(session, user, account_id, "withdraw", payload.amount)


@router.get(
    "/{account_id}/transactions",
    response_model=list[TransactionRead],
    summary="Read a paginated account statement",
    responses={404: {"description": "Account not found."}},
)
async def get_transactions(
    account_id: UUID,
    user: CurrentUser,
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """Return only this account's entries, newest first."""
    return await list_transactions(session, user, account_id, limit, offset)
