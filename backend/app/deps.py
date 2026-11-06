from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import CurrentUser, current_user
from .db import get_session
from .errors import api_error


async def owned_portfolio(portfolio_id: str, user: CurrentUser = Depends(current_user),
                          session: AsyncSession = Depends(get_session)) -> dict:
    try:
        row = (await session.execute(
            text("SELECT id, user_id, name, created_at FROM portfolios WHERE id = :p AND user_id = :u"),
            {"p": portfolio_id, "u": user.id})).mappings().first()
    except Exception:  # malformed UUID
        await session.rollback()
        row = None
    if row is None:
        raise api_error(404, "not_found", "Portfolio not found")
    return dict(row)
