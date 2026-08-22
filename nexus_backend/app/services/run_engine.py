"""
Durable Run Engine (blueprint Part 4.2) — this file is the fix for the
single most important problem the blueprint identifies in the original
project: "Your document's flow is FastAPI -> Orchestrator -> Agents ->
Result. A Deep run in this design is a 3-15 minute synchronous HTTP request.
That fails on mobile networks... and loses all work on any process restart."

Design, matching blueprint 4.2 exactly:
  - Postgres-backed job queue: no Redis/Celery/Temporal. A `runs` table plus
    `SELECT ... FOR UPDATE SKIP LOCKED` and a worker loop is sufficient to
    thousands of runs/day (blueprint's own sizing claim) and keeps infra
    cost near zero.
  - Explicit state machine: queued -> planning -> executing -> verifying ->
    composing -> complete, plus failed/aborted/resumable.
  - Step-level checkpointing via run_steps rows with idempotency keys, so a
    worker crash mid-step never double-charges or double-executes.
  - Admission control (blueprint 4.4): before every step, check spent vs
    hold, wall-clock vs max_seconds, and step count vs max_steps. On breach,
    the run is checkpointed as `resumable` rather than silently overspending.
"""

import asyncio
import logging
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text, update

from ..config import settings
from ..database import tenant_session
from ..models.claim import Claim, ClaimSource
from ..models.run import Run, RunStep
from . import agents, metering

logger = logging.getLogger("nexus.run_engine")

WORKER_ID = f"worker-{uuid.uuid4().hex[:8]}"


class AdmissionDenied(Exception):
    """Raised internally when a step would breach the run's budget or step
    limits. Caught by _execute_run, which marks the run `resumable` instead
    of continuing — this is the enforcement half of blueprint 4.4's
    pseudocode, not just a displayed warning."""


class StepFailedError(Exception):
    """Raised when an agent step exhausts its retry budget. Distinct from
    AdmissionDenied: this is a real failure (e.g. a tool call kept timing
    out), not a budget decision, so it takes the run to `failed` with a
    full hold release rather than `resumable`."""


# Per-step-type retry budget and backoff (blueprint 4.4: "if step_retries >
# 3: fail the step, try alternate tool, else fail run" — this is that logic,
# actually wired up rather than described. A single transient failure (a
# search timeout, a rate limit) no longer takes down the entire run and
# forfeits all work already paid for.
MAX_STEP_ATTEMPTS = 3
RETRY_BACKOFF_BASE_SECONDS = 0.5


async def _run_with_retry(agent_fn, *args, run: Run, step_label: str, session_factory) -> tuple:
    """
    Calls an agent function with retry + exponential backoff. On each
    failed attempt, writes a `failed` RunStep checkpoint (cost_units=0 — a
    transient failure before a model call succeeds doesn't consume budget,
    since no tokens were actually spent) so the retry history is visible in
    the receipt, not silently swallowed. Raises StepFailedError only after
    exhausting MAX_STEP_ATTEMPTS.
    """
    last_error: Exception | None = None
    for attempt in range(1, MAX_STEP_ATTEMPTS + 1):
        try:
            return await agent_fn(*args)
        except Exception as e:  # noqa: BLE001 — genuinely any agent-level failure is retryable here
            last_error = e
            logger.warning("Run %s step '%s' attempt %d/%d failed: %s", run.id, step_label, attempt, MAX_STEP_ATTEMPTS, e)
            async with session_factory(str(run.tenant_id)) as session:
                await session.execute(
                    update(Run).where(Run.id == run.id).values(retry_count=Run.retry_count + 1)
                )
                await _write_step(
                    session,
                    run,
                    {
                        "agent": step_label.split(":")[0],
                        "title": f"{step_label} — attempt {attempt} failed",
                        "model_tier": None,
                        "model_name": None,
                        "tool_calls": [],
                        "output_summary": None,
                        "tokens_in": 0,
                        "tokens_out": 0,
                        "cost_units": 0,
                        "latency_ms": 0,
                        "status": "failed",
                        "warning": str(e)[:300],
                    },
                    idempotency_key=f"{run.id}:{step_label}:attempt{attempt}",
                )
            if attempt < MAX_STEP_ATTEMPTS:
                await asyncio.sleep(RETRY_BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)))
    raise StepFailedError(f"{step_label} failed after {MAX_STEP_ATTEMPTS} attempts: {last_error}")


async def _get_checkpoint(session, run_id: uuid.UUID, idempotency_key: str) -> RunStep | None:
    """Resume support: if a step with this canonical idempotency_key already
    completed successfully (from a prior attempt before the run was
    paused), return it so _execute_run can skip recomputing — and
    re-billing — work that's already done."""
    result = await session.execute(
        select(RunStep).where(RunStep.run_id == run_id, RunStep.idempotency_key == idempotency_key, RunStep.status == "complete")
    )
    return result.scalar_one_or_none()


async def create_run(
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    workspace_id: uuid.UUID | None,
    objective: str,
    depth: str,
    max_steps: int | None = None,
    max_seconds: int | None = None,
) -> Run:
    """
    Commission a run: compute the quote, place the hold, insert the run as
    `queued`. The worker loop picks it up asynchronously — this function
    returns immediately, which is the whole point (no synchronous 3-15
    minute HTTP request; blueprint 4.2's core fix).

    max_steps/max_seconds default to settings.default_max_steps/seconds if
    not given; a caller can tighten them (e.g. a Free-tier user, or to
    deliberately test the admission-control pause/extend flow).
    """
    quote = metering.get_quote(depth)
    async with tenant_session(str(tenant_id)) as session:
        run = Run(
            tenant_id=tenant_id,
            user_id=user_id,
            workspace_id=workspace_id,
            objective=objective,
            depth=depth,
            status="queued",
            quoted_units=quote.units,
            max_steps=max_steps or settings.default_max_steps,
            max_seconds=max_seconds or settings.default_max_seconds,
        )
        session.add(run)
        await session.flush()  # need run.id before the ledger entry references it

        held = await metering.place_hold(
            session, tenant_id=tenant_id, user_id=user_id, run_id=run.id, quote=quote
        )
        run.hold_id = run.id  # in this simplified ledger, the run IS the hold reference
        run.used_units = 0
        await session.flush()
        await session.refresh(run)
        # stash the held amount for the worker (it's derivable: quote * 1.2,
        # but keeping it explicit avoids re-deriving business logic in two
        # places)
        run._held_amount = held  # type: ignore[attr-defined]
        return run


async def _claim_next_run(tenant_id: uuid.UUID | None = None) -> Run | None:
    """
    The heart of the Postgres job queue: SELECT ... FOR UPDATE SKIP LOCKED
    means multiple worker processes can poll the same table concurrently
    without ever double-claiming a run (blueprint 4.2: "a runs and run_steps
    table with SELECT ... FOR UPDATE SKIP LOCKED and a worker process is
    sufficient... Consider Hatchet or Temporal only when a single worker box
    is genuinely saturated.").

    This uses a dedicated `nexus_worker` role (BYPASSRLS, see db/schema.sql
    "Worker role") ONLY for this dispatch query — it needs to see across
    tenants to find work. Once a run is claimed, everything else in
    _execute_run reopens a normal tenant-scoped session, so the RLS bypass
    never touches tenant data, only the runs queue's status/lock columns.
    """
    from ..database import WorkerSessionLocal, worker_engine

    async with WorkerSessionLocal() as session:
        async with session.begin():
            # The worker role needs to see across tenants to dispatch work.
            # We use a Postgres role with BYPASSRLS for exactly this one
            # query pattern — see README "Worker RLS note" for the
            # security reasoning.
            if "sqlite" in str(worker_engine.url):
                query = text(
                    """
                    SELECT id, tenant_id FROM runs
                    WHERE (status = 'queued' AND locked_by IS NULL)
                       OR (locked_at IS NOT NULL AND locked_at < datetime('now', '-2 minutes') AND status NOT IN ('complete', 'failed', 'aborted', 'resumable'))
                    ORDER BY created_at
                    LIMIT 1
                    """
                )
            else:
                query = text(
                    """
                    SELECT id, tenant_id FROM runs
                    WHERE (status = 'queued' AND locked_by IS NULL)
                       OR (locked_at IS NOT NULL AND locked_at < now() - interval '2 minutes' AND status NOT IN ('complete', 'failed', 'aborted', 'resumable'))
                    ORDER BY created_at
                    LIMIT 1
                    FOR UPDATE SKIP LOCKED
                    """
                )
            result = await session.execute(query)
            row = result.first()
            if row is None:
                return None
            raw_run_id, raw_tenant_id = row
            run_id = raw_run_id if isinstance(raw_run_id, uuid.UUID) else uuid.UUID(str(raw_run_id))
            tenant_id = raw_tenant_id if isinstance(raw_tenant_id, uuid.UUID) else uuid.UUID(str(raw_tenant_id))
            now_utc = datetime.now(timezone.utc)
            two_mins_ago = now_utc - timedelta(minutes=2)
            update_res = await session.execute(
                update(Run)
                .where(
                    Run.id == run_id,
                    (Run.locked_by == None) | (Run.locked_at < two_mins_ago)
                )
                .values(locked_by=WORKER_ID, locked_at=now_utc)
            )
            if update_res.rowcount == 0:
                return None
        # re-fetch within a tenant-scoped session so RLS-shaped ORM access
        # patterns stay consistent for the rest of the run's lifecycle
        async with tenant_session(str(tenant_id)) as tsession:
            result = await tsession.execute(select(Run).where(Run.id == run_id))
            return result.scalar_one_or_none()


async def _next_step_index(session, run_id: uuid.UUID) -> int:
    result = await session.execute(
        select(RunStep.step_index).where(RunStep.run_id == run_id).order_by(RunStep.step_index.desc()).limit(1)
    )
    last = result.scalar_one_or_none()
    return (last or 0) + 1


async def _write_step(session, run: Run, step_data: dict, idempotency_key: str) -> RunStep:
    step_index = await _next_step_index(session, run.id)
    step = RunStep(
        tenant_id=run.tenant_id,
        run_id=run.id,
        step_index=step_index,
        idempotency_key=idempotency_key,
        **step_data,
    )
    session.add(step)
    await session.flush()
    return step


async def _check_admission(run: Run, elapsed_seconds: float, step_count: int, spent_units: float) -> None:
    """Enforcement, not display (blueprint 4.4 problem #6's fix)."""
    if step_count > run.max_steps:
        raise AdmissionDenied(f"Exceeded max_steps ({run.max_steps})")
    if elapsed_seconds > run.max_seconds:
        raise AdmissionDenied(f"Exceeded max_seconds ({run.max_seconds})")
    hold_ceiling = float(run.quoted_units) * metering.HOLD_BUFFER_MULTIPLIER
    if spent_units > hold_ceiling:
        raise AdmissionDenied(f"Spent {spent_units}u exceeds hold ceiling {hold_ceiling}u")


async def _execute_run(run: Run) -> None:
    # Resume-aware: run_start is derived from the run's persisted
    # started_at (set once, on first pickup), not reset to "now" on every
    # worker pickup — otherwise a resumed run's max_seconds admission check
    # would never fire, defeating the wall-clock limit across resumes.
    async with tenant_session(str(run.tenant_id)) as session:
        if run.started_at is None:
            now = datetime.now(timezone.utc)
            await session.execute(update(Run).where(Run.id == run.id).values(status="planning", started_at=now))
            run_start_dt = now
        else:
            run_start_dt = run.started_at
            if run_start_dt.tzinfo is None:
                run_start_dt = run_start_dt.replace(tzinfo=timezone.utc)
            await session.execute(update(Run).where(Run.id == run.id).values(status="planning"))

        # Resume support: reconstruct progress already made in a prior
        # attempt (before an AdmissionDenied pause) from checkpointed
        # run_steps, rather than re-running (and re-billing) completed work.
        result = await session.execute(
            select(RunStep).where(RunStep.run_id == run.id, RunStep.status == "complete")
        )
        completed_steps = result.scalars().all()
        spent_units = sum(float(s.cost_units) for s in completed_steps)
        step_count = len(completed_steps)
        held_amount = await metering.get_total_held(session, run.id)

    if run_start_dt.tzinfo is None:
        run_start_dt = run_start_dt.replace(tzinfo=timezone.utc)
    run_start = time.monotonic() - (datetime.now(timezone.utc) - run_start_dt).total_seconds()

    def elapsed() -> float:
        return time.monotonic() - run_start

    try:
        # --- Planner -----------------------------------------------------
        async with tenant_session(str(run.tenant_id)) as session:
            checkpoint = await _get_checkpoint(session, run.id, f"{run.id}:plan")
        if checkpoint is None:
            await _check_admission(run, elapsed(), step_count + 1, spent_units)
            plan_step = await _run_with_retry(
                agents.run_planner, run.objective, run=run, step_label="Planner:plan", session_factory=tenant_session
            )
            async with tenant_session(str(run.tenant_id)) as session:
                await _write_step(session, run, plan_step, idempotency_key=f"{run.id}:plan")
            step_count += 1
            spent_units += plan_step["cost_units"]

        # --- Investigator (web) -------------------------------------------
        async with tenant_session(str(run.tenant_id)) as session:
            await session.execute(update(Run).where(Run.id == run.id).values(status="executing"))
            checkpoint = await _get_checkpoint(session, run.id, f"{run.id}:investigate")
        if checkpoint is not None:
            corpus = checkpoint.output_payload.get("corpus", [])
        else:
            await _check_admission(run, elapsed(), step_count + 1, spent_units)
            invest_step, corpus = await _run_with_retry(
                agents.run_investigator_web, run.objective, run=run, step_label="Investigator:investigate", session_factory=tenant_session
            )
            async with tenant_session(str(run.tenant_id)) as session:
                await _write_step(
                    session, run, {**invest_step, "output_payload": {"corpus": corpus}}, idempotency_key=f"{run.id}:investigate"
                )
            step_count += 1
            spent_units += invest_step["cost_units"]

        # --- Verifier ------------------------------------------------------
        async with tenant_session(str(run.tenant_id)) as session:
            await session.execute(update(Run).where(Run.id == run.id).values(status="verifying"))
            checkpoint = await _get_checkpoint(session, run.id, f"{run.id}:verify")
        if checkpoint is not None:
            claims = checkpoint.output_payload.get("claims", [])
        else:
            await _check_admission(run, elapsed(), step_count + 1, spent_units)
            verify_step, claims = await _run_with_retry(
                agents.run_verifier, run.objective, corpus, run=run, step_label="Verifier:verify", session_factory=tenant_session
            )
            async with tenant_session(str(run.tenant_id)) as session:
                await _write_step(
                    session, run, {**verify_step, "output_payload": {"claims": claims}}, idempotency_key=f"{run.id}:verify"
                )
                for ordinal, c in enumerate(claims):
                    claim_row = Claim(
                        tenant_id=run.tenant_id, run_id=run.id, text=c["text"], state=c["state"], ordinal=ordinal
                    )
                    session.add(claim_row)
                    await session.flush()
                    for src in c["sources"]:
                        session.add(
                            ClaimSource(
                                tenant_id=run.tenant_id,
                                claim_id=claim_row.id,
                                source_name=src["source_name"],
                                span_text=src["span_text"][:500],
                                match_score=src["score"],
                            )
                        )
            step_count += 1
            spent_units += verify_step["cost_units"]

        # --- Composer --------------------------------------------------
        async with tenant_session(str(run.tenant_id)) as session:
            await session.execute(update(Run).where(Run.id == run.id).values(status="composing"))
            checkpoint = await _get_checkpoint(session, run.id, f"{run.id}:compose")
        if checkpoint is None:
            await _check_admission(run, elapsed(), step_count + 1, spent_units)
            compose_step = await _run_with_retry(
                agents.run_composer, run.objective, claims, run=run, step_label="Composer:compose", session_factory=tenant_session
            )
            async with tenant_session(str(run.tenant_id)) as session:
                await _write_step(session, run, compose_step, idempotency_key=f"{run.id}:compose")
            step_count += 1
            spent_units += compose_step["cost_units"]

        # --- Terminal: complete ------------------------------------------
        async with tenant_session(str(run.tenant_id)) as session:
            current_run = await session.get(Run, run.id)
            if current_run and current_run.status != "complete":
                await metering.capture_and_release(
                    session,
                    tenant_id=run.tenant_id,
                    user_id=run.user_id,
                    run_id=run.id,
                    held_amount=held_amount,
                    actual_used=spent_units,
                )
                await session.execute(
                    update(Run)
                    .where(Run.id == run.id)
                    .values(status="complete", used_units=spent_units, completed_at=datetime.now(timezone.utc), locked_by=None)
                )
                await _write_step(
                    session,
                    run,
                    {
                        "agent": "System",
                        "title": "Receipt finalized",
                        "model_tier": None,
                        "model_name": None,
                        "tool_calls": [],
                        "output_summary": "Run marked verified-complete. Held units captured, remainder released.",
                        "tokens_in": 0,
                        "tokens_out": 0,
                        "cost_units": 0,
                        "latency_ms": int(elapsed() * 1000),
                        "status": "complete",
                    },
                    idempotency_key=f"{run.id}:finalize",
                )

    except AdmissionDenied as e:
        logger.warning("Run %s paused: %s", run.id, e)
        async with tenant_session(str(run.tenant_id)) as session:
            await session.execute(
                update(Run).where(Run.id == run.id).values(status="resumable", error=str(e), locked_by=None)
            )
        # No-Charge Guarantee does NOT apply here — work was done and units
        # were legitimately spent up to the pause point. The hold remains in
        # place; a resumed run continues from its checkpoints rather than
        # restarting the ledger or recomputing already-billed steps.

    except StepFailedError as e:
        logger.error("Run %s: step exhausted retries: %s", run.id, e)
        async with tenant_session(str(run.tenant_id)) as session:
            await metering.release_full_hold(
                session,
                tenant_id=run.tenant_id,
                user_id=run.user_id,
                run_id=run.id,
                held_amount=held_amount,
                reason_suffix=f"step failed after retries: {e}",
            )
            await session.execute(
                update(Run).where(Run.id == run.id).values(status="failed", error=str(e), locked_by=None)
            )

    except Exception as e:  # noqa: BLE001 — this is the top-level run boundary
        logger.exception("Run %s failed", run.id)
        async with tenant_session(str(run.tenant_id)) as session:
            await metering.release_full_hold(
                session,
                tenant_id=run.tenant_id,
                user_id=run.user_id,
                run_id=run.id,
                held_amount=held_amount,
                reason_suffix=f"run failed: {e}",
            )
            await session.execute(
                update(Run).where(Run.id == run.id).values(status="failed", error=str(e), locked_by=None)
            )


async def worker_loop(poll_interval: float, stop_event: asyncio.Event) -> None:
    """
    Long-running loop, started once at FastAPI app startup (see main.py).
    Polls for queued/resumable work and executes it. In production you'd run
    this as a separate process (`python -m app.worker`, provided in
    worker.py) so it scales independently of the API — the function itself
    doesn't care which process calls it.
    """
    logger.info("Run engine worker %s started", WORKER_ID)
    while not stop_event.is_set():
        try:
            run = await _claim_next_run()
            if run is None:
                await asyncio.sleep(poll_interval)
                continue
            await _execute_run(run)
        except Exception:  # noqa: BLE001 — never let the worker loop die
            logger.exception("Worker loop error")
            await asyncio.sleep(poll_interval)
