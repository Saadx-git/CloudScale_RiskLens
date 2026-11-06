from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, admin_user
from ..config import get_settings
from ..db import get_session
from ..schemas import AdminUploadIn
from ..services import storage

router = APIRouter()


@router.post("/admin/prices/uploads")
async def price_upload(body: AdminUploadIn, _: CurrentUser = Depends(admin_user)):
    key = f"prices/manual/{body.date.isoformat()}.csv"
    signed = storage.get_storage().presign_put(get_settings().data_bucket, key, "text/csv", None, 300)
    return {"key": key, **signed}


@router.get("/admin/ingest-runs")
async def ingest_runs(_: CurrentUser = Depends(admin_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(text("""SELECT id, s3_key, source, price_date, rows_inserted, rows_rejected, status,
        detail, created_at FROM ingest_runs ORDER BY id DESC LIMIT 30"""))).mappings().all()
    return [dict(r) for r in rows]
