import pytest_asyncio
import sqlalchemy as sa
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.broker import broker
from app.database import Base, get_db
from app.main_api import app
from app.models import Currency

_TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

_SEED_CURRENCIES = [
    {"code": "RUB", "name": "Russian Ruble"},
    {"code": "USD", "name": "US Dollar"},
    {"code": "EUR", "name": "Euro"},
]


@pytest_asyncio.fixture(scope="session")
async def engine():
    _engine = create_async_engine(_TEST_DB_URL, echo=False)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(sa.insert(Currency).values(_SEED_CURRENCIES))
    yield _engine
    await _engine.dispose()


@pytest_asyncio.fixture
async def db_session(engine):
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, monkeypatch):
    """HTTP client with DB and broker overrides."""

    async def override_get_db():
        yield db_session

    async def fake_publish(*args, **kwargs):
        pass

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(broker, "publish", fake_publish)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
