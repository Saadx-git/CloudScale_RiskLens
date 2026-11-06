import json

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, current_user
from ..db import get_session
from ..schemas import ScenarioIn

router = APIRouter()


@router.get("/scenarios")
async def list_scenarios(user: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(text("""SELECT id, name, shocks, source, prompt, created_at FROM scenarios
        WHERE user_id IS NULL OR user_id = :u ORDER BY (user_id IS NOT NULL), id"""), {"u": user.id})).mappings().all()
    return [dict(r) for r in rows]


@router.post("/scenarios", status_code=201)
async def create_scenario(body: ScenarioIn, user: CurrentUser = Depends(current_user),
                          session: AsyncSession = Depends(get_session)):
    r = (await session.execute(text("""INSERT INTO scenarios (user_id, name, shocks, source)
        VALUES (:u, :n, CAST(:s AS jsonb), 'custom') RETURNING id, name, shocks, source, created_at"""),
        {"u": user.id, "n": body.name, "s": json.dumps(body.shocks.model_dump())})).mappings().one()
    await session.commit()
    return dict(r)
