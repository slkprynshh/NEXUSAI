"""
Database engine and tenant-scoped session factory.

The single rule this file exists to enforce: every request-scoped session
sets `app.current_tenant` via `SET LOCAL` (transaction-scoped, not
connection-scoped) before touching a single table. `SET LOCAL` is critical
here rather than `SET` — with a connection pool, a bare `SET` would leak one
tenant's context onto the next request that happens to reuse that
connection. `SET LOCAL` resets automatically at transaction end regardless
of pooling.

Nothing in the API or service layer should ever hand-write `WHERE tenant_id
= ...` — Postgres RLS (db/schema.sql) is the enforcement boundary, not
application code. This is what blueprint Part 4.2 point #10 asks for
literally: "Tenant-scoped schema + Postgres RLS from day one," not
"remember to filter by tenant_id in every query."
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from .config import settings

# NullPool rather than a persistent connection pool: asyncpg connections are
# bound to the event loop that created them, and a pooled connection reused
# across different loops (e.g. one loop per pytest-asyncio test function, or
# a Lambda-style cold start) raises "attached to a different loop" errors.
# NullPool opens a fresh connection per checkout instead. At the concurrency
# this app targets (blueprint 6.4's few-thousand-runs/day estimate), the
# extra connection-setup cost is negligible; swap back to the default
# pool if profiling ever shows otherwise.
engine = create_async_engine(settings.database_url, poolclass=NullPool)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

# Separate engine/session for the worker's cross-tenant dispatch query only.
# See config.py `worker_database_url` and db/schema.sql "Worker role".
worker_engine = create_async_engine(settings.worker_database_url, poolclass=NullPool)
WorkerSessionLocal = async_sessionmaker(worker_engine, expire_on_commit=False)


@asynccontextmanager
async def tenant_session(tenant_id: str) -> AsyncGenerator[AsyncSession, None]:
    """
    Yields a session with RLS tenant context set for the lifetime of one
    transaction. Use this everywhere instead of a bare SessionLocal().
    """
    async with SessionLocal() as session:
        async with session.begin():
            if "sqlite" not in str(engine.url):
                await session.execute(
                    text("SELECT set_config('app.current_tenant', :tid, true)"),
                    {"tid": tenant_id},
                )
            yield session
        # session.begin() commits on clean exit / rolls back on exception


async def get_tenant_session(tenant_id: str) -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency wrapper around tenant_session."""
    async with tenant_session(tenant_id) as session:
        yield session


@asynccontextmanager
async def get_db(identity) -> AsyncGenerator[AsyncSession, None]:
    """Context manager yielding a tenant-isolated AsyncSession for an Identity."""
    async with tenant_session(str(identity.tenant_id)) as session:
        yield session
