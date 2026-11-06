from dataclasses import dataclass, field, fields
from pathlib import Path


@dataclass
class RiskConfig:
    lookback_days: int = 252
    hist_var_days: int = 504
    hist_var_min_days: int = 250
    risk_free_annual: float = 0.11
    mc_paths: int = 10000
    mc_horizon_days: int = 21
    regime_vol_multiplier: dict = field(default_factory=lambda: {"calm": 1.0, "volatile": 1.25, "stressed": 1.6})
    regime_window: int = 20
    rate_equity_sens_pct_per_100bps: float = -1.5
    rate_bank_sens_pct_per_100bps: float = 0.5


def load_config(path: str | None = None) -> RiskConfig:
    """Load config/risk.yaml; falls back to defaults when the file or PyYAML is missing."""
    p = Path(path) if path else Path(__file__).resolve().parent.parent / "config" / "risk.yaml"
    try:
        import yaml

        data = yaml.safe_load(p.read_text()) or {}
    except (ImportError, OSError):
        return RiskConfig()
    known = {f.name for f in fields(RiskConfig)}
    return RiskConfig(**{k: v for k, v in data.items() if k in known})
