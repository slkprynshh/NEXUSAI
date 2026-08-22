"""
NEXUS AI — backend entry point.

Starts the FastAPI app AND the run-engine worker loop (blueprint 4.2) in the
same process for local dev / small-scale deployment, exactly as the
blueprint recommends: "a runs and run_steps table with SELECT ... FOR UPDATE
SKIP LOCKED and a worker process is sufficient to thousands of runs/day...
Consider Hatchet or Temporal only when a single worker box is genuinely
saturated." At real scale, run `python -m app.worker` as a separate process
(provided) instead of the in-process task below — the run_engine code
doesn't change either way.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import uuid
from .api import auth, billing, developer_keys, documents, evals, integrations, receipts, reports, runs, subscriptions, users, workspaces
from .config import settings
from .database import engine
from .models.base import Base
from .models.workspace import Tenant, User
from .services.run_engine import worker_loop

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("nexus")

@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_event = asyncio.Event()
    if "sqlite" in str(engine.url):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        # Seed demo user/tenant if missing
        from .database import SessionLocal
        async with SessionLocal() as session:
            async with session.begin():
                tenant_id = uuid.UUID("33333333-3333-3333-3333-333333333333")
                user_id = uuid.UUID("44444444-4444-4444-4444-444444444444")
                existing = await session.get(Tenant, tenant_id)
                if not existing:
                    session.add(Tenant(id=tenant_id, name="Demo Tenant"))
                    session.add(User(id=user_id, tenant_id=tenant_id, email="demo@nexus.ai", plan="pro", units_balance=84))

    worker_task = asyncio.create_task(worker_loop(settings.worker_poll_interval_seconds, stop_event))
    logger.info("NEXUS backend started — run engine worker active in-process")
    yield
    stop_event.set()
    worker_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="NEXUS AI API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten before production
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(runs.router)
app.include_router(reports.router)
app.include_router(receipts.router)
app.include_router(users.router)
app.include_router(documents.router)
app.include_router(billing.router)
app.include_router(integrations.router)
app.include_router(evals.router)
app.include_router(developer_keys.router)
app.include_router(subscriptions.router)


@app.get("/health", tags=["meta"])
async def health():
    return {"status": "ok"}
