from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from .config import get_settings

_engine: AsyncEngine | None = None
_maker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine, _maker
    if _engine is None:
        s = get_settings()
        url = f"postgresql+asyncpg://{s.db_user}:{s.db_password}@{s.db_host}:{s.db_port}/{s.db_name}"
        _engine = create_async_engine(url, pool_size=5, max_overflow=5, pool_pre_ping=True,
                                      connect_args={"ssl": "require"} if s.db_ssl else {})
        _maker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


async def get_session():
    get_engine()
    assert _maker is not None
    async with _maker() as session:
        yield session


async def dispose_engine() -> None:
    global _engine, _maker
    if _engine is not None:
        await _engine.dispose()
    _engine = _maker = None
