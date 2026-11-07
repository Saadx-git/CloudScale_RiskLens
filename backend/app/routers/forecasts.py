
from datetime import date as Date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth import CurrentUser, current_user
from ..db import get_session
from ..deps import owned_portfolio
from ..errors import api_error
from ..services import forecast as svc
from ..services.sagemaker import SageMakerError

router = APIRouter()


def _unavailable(e: Exception):
    return api_error(503, "forecast_unavailable", "The forecast model is not available right now. Try again shortly.")


@router.get("/portfolios/{portfolio_id}/forecast")
async def portfolio_forecast(horizon: int = Query(default=21), p: dict = Depends(owned_portfolio),
                             session: AsyncSession = Depends(get_session)):
    if horizon not in (5, 21):
        raise api_error(422, "validation_error", "horizon must be 5 or 21")
    try:
        r = await svc.portfolio_forecast(session, p["id"])
    except SageMakerError as e:
        raise _unavailable(e) from e
    except ValueError as e:
        raise api_error(422, "insufficient_data", str(e)) from e
    # top level mirrors the requested horizon; "horizons" carries both
    return {**r, "horizon": horizon, **r["horizons"][horizon]}


@router.get("/forecasts/evaluation")
async def evaluation(user: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    r = await svc.evaluation(session)
    if r is None:
        raise api_error(404, "no_evaluation", "No model evaluation has been recorded yet")
    return r


@router.get("/forecasts/backtest")
async def backtest(date: Date, series: str | None = None, ticker: str | None = None,
                   user: CurrentUser = Depends(current_user), session: AsyncSession = Depends(get_session)):
    name = series or ticker
    if not name:
        raise api_error(422, "validation_error", "series is required")
    try:
        return await svc.backtest(session, name.upper(), date)
    except SageMakerError as e:
        raise _unavailable(e) from e
    except KeyError as e:
        raise api_error(422, "unknown_series", f"No price data for {name}") from e
    except ValueError as e:
        raise api_error(422, "out_of_validation_period", str(e)) from e
