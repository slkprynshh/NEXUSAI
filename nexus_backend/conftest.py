import asyncio
import httpx
import pytest
import pytest_asyncio
from app.main import app
from app.database import engine
from app.models.base import Base

@pytest_asyncio.fixture(autouse=True, scope="function")
async def init_sqlite_db():
    if "sqlite" in str(engine.url):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield

@pytest_asyncio.fixture
async def client(init_sqlite_db):
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            await asyncio.sleep(0.2)
            yield client
