from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, current_user
from ..config import get_settings
from ..db import get_session
from ..deps import owned_portfolio
from ..errors import api_error
from ..schemas import JobIn
from ..services import queue, storage

router = APIRouter()


@router.post("/portfolios/{portfolio_id}/jobs", status_code=202)
async def create_job(body: JobIn, p: dict = Depends(owned_portfolio), user: CurrentUser = Depends(current_user),
                     session: AsyncSession = Depends(get_session)):
    job_id = str((await session.execute(text(
        "INSERT INTO jobs (user_id, portfolio_id, type) VALUES (:u, :p, :t) RETURNING id"),
        {"u": user.id, "p": p["id"], "t": body.type})).scalar())
    await session.commit()
    queue.get_queue().send({"job_id": job_id, "type": body.type, "portfolio_id": str(p["id"]), "user_id": user.id})
    return {"job_id": job_id, "status": "queued"}


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, user: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    try:
        row = (await session.execute(text("""SELECT id, type, status, params, result, s3_key, error, created_at, finished_at
            FROM jobs WHERE id = :j AND user_id = :u"""), {"j": job_id, "u": user.id})).mappings().first()
    except Exception:
        await session.rollback()
        row = None
    if row is None:
        raise api_error(404, "not_found", "Job not found")
    out = dict(row)
    if out["type"] == "report" and out["status"] == "done" and out["s3_key"]:
        out["download_url"] = storage.get_storage().presign_get(get_settings().reports_bucket, out["s3_key"], 900)
    return out
