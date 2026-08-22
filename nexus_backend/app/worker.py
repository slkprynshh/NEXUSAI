"""
Standalone run-engine worker process.

Run as `python -m app.worker`. At real scale, run several of these — the
job queue's SELECT ... FOR UPDATE SKIP LOCKED (services/run_engine.py) makes
concurrent workers safe with zero coordination beyond the database.
Blueprint 4.2: "Consider Hatchet or Temporal only when a single worker box
is genuinely saturated" — scaling by adding more of this process is the
intended path before reaching for heavier infra.
"""

import asyncio
import logging

from .config import settings
from .services.run_engine import worker_loop

logging.basicConfig(level=logging.INFO)


async def main():
    stop_event = asyncio.Event()
    try:
        await worker_loop(settings.worker_poll_interval_seconds, stop_event)
    except KeyboardInterrupt:
        stop_event.set()


if __name__ == "__main__":
    asyncio.run(main())
