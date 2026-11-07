from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import dispose_engine
from .errors import install_handlers
from .routers import admin, ai, forecasts, jobs, limits, loadtest, meta, portfolios, risk, scenarios


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="RiskLens API", lifespan=lifespan)
    origins = [s.frontend_origin]
    if s.dev_auth or s.frontend_origin.startswith("http://localhost"):
        origins.append("http://localhost:5173")
    app.add_middleware(CORSMiddleware, allow_origins=sorted(set(origins)), allow_methods=["*"],
                       allow_headers=["Authorization", "Content-Type", "X-Loadtest-Key"])
    install_handlers(app)
    api = APIRouter(prefix="/api/v1")
    for r in (meta, portfolios, risk, scenarios, ai, forecasts, jobs, limits, admin, loadtest):
        api.include_router(r.router)
    app.include_router(api)
    # ALB health check path (spec: GET /healthz) lives at the root, not under /api/v1
    app.add_api_route("/healthz", meta.healthz, methods=["GET"], include_in_schema=False)
    return app


app = create_app()
