from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class PortfolioIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class HoldingIn(BaseModel):
    ticker: str = Field(min_length=1, max_length=12)
    quantity: float = Field(gt=0)
    avg_cost: float | None = Field(default=None, ge=0)


class Shocks(BaseModel):
    kse100_pct: float = Field(default=0, ge=-60, le=60)
    usdpkr_pct: float = Field(default=0, ge=-30, le=100)
    gold_pct: float = Field(default=0, ge=-50, le=100)
    rate_bps: int = Field(default=0, ge=-1000, le=1000)
    sector_pct: dict[str, float] = Field(default_factory=dict)


class ScenarioIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    shocks: Shocks


class StressIn(BaseModel):
    scenario_id: int | None = None
    shocks: Shocks | None = None


class JobIn(BaseModel):
    type: Literal["montecarlo", "stress_all", "report"]


class LimitIn(BaseModel):
    metric: Literal["var95_1d_pct", "max_drawdown", "hhi", "single_asset_weight"]
    threshold: float
    active: bool = True


class ProfilePatch(BaseModel):
    alert_opt_in: bool


class AdminUploadIn(BaseModel):
    date: date
