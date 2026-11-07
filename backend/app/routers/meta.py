import asyncio
import logging

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, current_user
from ..config import get_settings
from ..db import get_session
from ..errors import api_error
from ..schemas import DeleteAccountIn, ProfilePatch
from ..services import notify
from ..services import risk as risk_svc
from ..services.storage import get_storage

log = logging.getLogger(__name__)

router = APIRouter()


@router.get("/healthz")
async def healthz(session: AsyncSession = Depends(get_session)):
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}


@router.get("/me")
async def me(user: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    r = (await session.execute(text("SELECT id, email, alert_opt_in, sns_subscription_arn, created_at FROM users "
                                    "WHERE id = :u"), {"u": user.id})).mappings().one()
    arn = r["sns_subscription_arn"]
    sub = "none"
    if r["alert_opt_in"] and arn:
        try:
            sub = await asyncio.to_thread(notify.get_notifier().subscription_status, arn)
        except Exception:  # noqa: BLE001 - a status lookup must never break /me
            sub = "unknown"
    return {**{k: v for k, v in r.items() if k != "sns_subscription_arn"}, "is_admin": user.is_admin,
            "alert_subscription": sub}


def _quiet_unsubscribe(n, arn: str) -> None:
    try:
        n.unsubscribe(arn)
    except Exception:  # noqa: BLE001 - a pending/expired subscription may refuse; opting out must still succeed
        pass


@router.patch("/me")
async def patch_me(body: ProfilePatch, user: CurrentUser = Depends(current_user),
                   session: AsyncSession = Depends(get_session)):
    row = (await session.execute(text("SELECT alert_opt_in, sns_subscription_arn FROM users WHERE id = :u"),
                                 {"u": user.id})).one()
    n = notify.get_notifier()
    arn = row.sns_subscription_arn
    if body.alert_opt_in:
        # always (re)subscribe the CURRENT email: SNS returns the same ARN for an existing subscription, re-sends the
        # confirmation while it is pending, and a changed email gets a fresh subscription (the old one is dropped)
        new = await asyncio.to_thread(n.subscribe, user.email, user.id)
        if arn and arn != new:
            await asyncio.to_thread(_quiet_unsubscribe, n, arn)
        arn = new
    elif arn:
        await asyncio.to_thread(_quiet_unsubscribe, n, arn)
        arn = None
    await session.execute(text("UPDATE users SET alert_opt_in = :o, sns_subscription_arn = :a WHERE id = :u"),
                          {"o": body.alert_opt_in, "a": arn, "u": user.id})
    await session.commit()
    return {"alert_opt_in": body.alert_opt_in}


@router.delete("/me")
async def delete_me(body: DeleteAccountIn, authorization: str | None = Header(default=None),
                    user: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    cfg = get_settings()
    arn = (await session.execute(text("SELECT sns_subscription_arn FROM users WHERE id = :u"), {"u": user.id})).scalar()
    if arn:
        await asyncio.to_thread(_quiet_unsubscribe, notify.get_notifier(), arn)
    st = get_storage()
    for bucket, prefix in ((cfg.uploads_bucket, f"uploads/{user.id}/"), (cfg.reports_bucket, f"reports/{user.id}/")):
        try:
            await asyncio.to_thread(st.delete_prefix, bucket, prefix)
        except Exception:  # noqa: BLE001 - the role may lack s3:DeleteObject/ListBucket; the DB delete must still happen
            log.warning("could not delete s3://%s/%s", bucket, prefix, exc_info=True)
    # every user-owned table cascades from users (portfolios, holdings, snapshots, stress, limits, events, jobs, reports, scenarios)
    await session.execute(text("DELETE FROM users WHERE id = :u"), {"u": user.id})
    await session.commit()
    if not (cfg.use_fakes or cfg.dev_auth):
        try:
            import boto3

            token = (authorization or "")[7:].strip()
            await asyncio.to_thread(boto3.client("cognito-idp", region_name=cfg.region).delete_user, AccessToken=token)
        except Exception as e:  # noqa: BLE001
            log.warning("cognito delete_user failed", exc_info=True)
            raise api_error(502, "cognito_delete_failed", "Your data was deleted, but the sign-in account could not be "
                            "removed. Sign out and contact support to finish.") from e
    return {"deleted": True}


@router.get("/data-status")
async def data_status(_: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    last = (await session.execute(text("SELECT max(date) FROM prices"))).scalar()
    run = (await session.execute(text(
        "SELECT s3_key, source, price_date, status, rows_inserted, created_at FROM ingest_runs "
        "ORDER BY id DESC LIMIT 1"))).mappings().first()
    return {"last_price_date": last, "last_ingest": dict(run) if run else None}


@router.get("/assets")
async def assets(_: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(text("""
        SELECT a.ticker, a.name, a.asset_class, a.sector, p.close AS last_close, p.date AS last_date
        FROM assets a LEFT JOIN LATERAL (SELECT close, date FROM prices WHERE asset_id = a.id
                                         ORDER BY date DESC LIMIT 1) p ON TRUE ORDER BY a.ticker"""))).mappings().all()
    return [dict(r) for r in rows]


@router.get("/assets/{ticker}/prices")
async def asset_prices(ticker: str, from_: str | None = Query(default=None, alias="from"), to: str | None = None,
                       _: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    from datetime import date as d

    def parse(v):
        try:
            return d.fromisoformat(v) if v else None
        except ValueError:
            raise api_error(422, "validation_error", "dates must be YYYY-MM-DD") from None

    rows = (await session.execute(text("""
        SELECT p.date, p.close, p.volume FROM prices p JOIN assets a ON a.id = p.asset_id
        WHERE a.ticker = :t AND (CAST(:f AS date) IS NULL OR p.date >= :f) AND (CAST(:to AS date) IS NULL OR p.date <= :to)
        ORDER BY p.date"""), {"t": ticker.upper(), "f": parse(from_), "to": parse(to)})).mappings().all()
    if not rows and not (await session.execute(text("SELECT 1 FROM assets WHERE ticker = :t"), {"t": ticker.upper()})).first():
        raise api_error(404, "not_found", "Unknown ticker")
    return [dict(r) for r in rows]


@router.get("/regime")
async def regime(_: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    hist = (await session.execute(text(
        "SELECT date, regime, kse_vol_20 FROM regime_history ORDER BY date DESC LIMIT 90"))).mappings().all()
    if hist:
        return {"latest": dict(hist[0]), "history": [dict(h) for h in reversed(hist)]}
    from risk_engine import regime as live_regime

    prices, _, _m = await risk_svc.load_matrix(session)
    r = await asyncio.to_thread(live_regime, prices, prices.index[-1], risk_svc.get_cfg())
    return {"latest": {"date": prices.index[-1].date(), **r}, "history": []}
