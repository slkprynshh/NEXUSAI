import asyncio
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from starlette.responses import StreamingResponse

from ..auth import Identity, get_current_identity
from ..database import tenant_session
from ..models.run import Run, RunStep
from ..schemas.api import ExtendRequest, QuoteOut, RunCreate, RunOut, RunStepOut
from ..services import metering
from ..services.run_engine import create_run

router = APIRouter()


@router.get("/runs/quote", response_model=QuoteOut, tags=["runs"])
@router.get("/plans/quote", response_model=QuoteOut, tags=["plans"])
async def get_quote(depth: str, identity: Identity = Depends(get_current_identity)):
    """Pre-flight quote (blueprint 5.1 rule #1: 'The quote is shown before
    every run, in units and in local currency.') Called by the frontend's
    commission screen live as the user changes the depth selector."""
    try:
        quote = metering.get_quote(depth)
    except ValueError:
        raise HTTPException(status_code=400, detail="Unknown run depth")
    async with tenant_session(str(identity.tenant_id)) as session:
        balance = await metering.get_balance(session, identity.user_id)
    hold_amount = quote.units * metering.HOLD_BUFFER_MULTIPLIER
    return QuoteOut(
        depth=depth,
        units=quote.units,
        cost_usd=quote.cost_usd,
        balance_after=round(balance - hold_amount, 2),
        exceeds_balance=balance < hold_amount,
    )


@router.get("/runs", response_model=list[RunOut], tags=["runs"])
async def list_runs(identity: Identity = Depends(get_current_identity)):
    """List all active and completed runs for current user/tenant."""
    async with tenant_session(str(identity.tenant_id)) as session:
        result = await session.execute(
            select(Run).where(Run.user_id == identity.user_id).order_by(Run.created_at.desc())
        )
        return result.scalars().all()


@router.post("/runs", response_model=RunOut, status_code=202, tags=["runs"])
async def commission_run(body: RunCreate, identity: Identity = Depends(get_current_identity)):
    """
    Commissions a run and returns immediately with status=queued — the
    Durable Run Engine's worker loop picks it up asynchronously. This is
    the fix for blueprint 4.2's core problem: no synchronous multi-minute
    HTTP request, ever.
    """
    try:
        run = await create_run(
            tenant_id=identity.tenant_id,
            user_id=identity.user_id,
            workspace_id=body.workspace_id,
            objective=body.objective,
            depth=body.depth,
            max_steps=body.max_steps,
            max_seconds=body.max_seconds,
        )
    except metering.InsufficientUnitsError as e:
        raise HTTPException(status_code=402, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return run


@router.post("/runs/{run_id}/extend", response_model=RunOut, tags=["runs"])
async def extend_run(run_id: uuid.UUID, body: ExtendRequest, identity: Identity = Depends(get_current_identity)):
    """
    Approve additional budget for a run paused at its admission-control
    ceiling (status='resumable') and requeue it. This is the human-in-the-
    loop half of blueprint Part 4.4's admission control — without this
    endpoint, a paused run has no way forward, which defeats the point of
    pausing instead of just failing.
    """
    async with tenant_session(str(identity.tenant_id)) as session:
        result = await session.execute(select(Run).where(Run.id == run_id))
        run = result.scalar_one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        if run.status != "resumable":
            raise HTTPException(status_code=409, detail=f"Run is not resumable (status={run.status})")

        try:
            await metering.extend_hold(
                session,
                tenant_id=identity.tenant_id,
                user_id=identity.user_id,
                run_id=run_id,
                additional_units=body.additional_units,
            )
        except metering.InsufficientUnitsError as e:
            raise HTTPException(status_code=402, detail=str(e))

        # Widen the ceiling by roughly what was approved (converted back
        # from units to a proportional step/time allowance) and requeue —
        # the worker's dispatcher query already picks up status='queued'.
        extra_steps = max(1, int(body.additional_units))
        extra_seconds = int(body.additional_units * 60)  # ~1 min budget per unit, a simple working default
        await session.execute(
            update(Run)
            .where(Run.id == run_id)
            .values(
                status="queued",
                error=None,
                max_steps=Run.max_steps + extra_steps,
                max_seconds=Run.max_seconds + extra_seconds,
            )
        )
        result = await session.execute(select(Run).where(Run.id == run_id))
        return result.scalar_one()


@router.get("/runs/{run_id}", response_model=RunOut, tags=["runs"])
async def get_run(run_id: uuid.UUID, identity: Identity = Depends(get_current_identity)):
    async with tenant_session(str(identity.tenant_id)) as session:
        result = await session.execute(select(Run).where(Run.id == run_id))
        run = result.scalar_one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")
        return run


@router.get("/runs/{run_id}/steps", response_model=list[RunStepOut], tags=["runs"])
async def get_run_steps(run_id: uuid.UUID, identity: Identity = Depends(get_current_identity)):
    async with tenant_session(str(identity.tenant_id)) as session:
        result = await session.execute(
            select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_index)
        )
        return result.scalars().all()


@router.get("/runs/{run_id}/stream", tags=["runs"])
async def stream_run(run_id: uuid.UUID, identity: Identity = Depends(get_current_identity)):
    """
    Server-Sent Events stream of run_steps as they're checkpointed by the
    worker. This is the real-backend counterpart to the frontend's
    AppState.advance_step() simulation (nexus_frontend/state.py) — swapping
    that mock timer for an EventSource against this endpoint is the "seam"
    described in the frontend README.
    """

    async def event_generator():
        seen_step_ids: set[str] = set()
        while True:
            async with tenant_session(str(identity.tenant_id)) as session:
                result = await session.execute(
                    select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_index)
                )
                steps = result.scalars().all()
                run_result = await session.execute(select(Run).where(Run.id == run_id))
                run = run_result.scalar_one_or_none()

            for step in steps:
                if str(step.id) not in seen_step_ids:
                    seen_step_ids.add(str(step.id))
                    payload = RunStepOut.model_validate(step).model_dump(mode="json")
                    yield f"data: {json.dumps(payload)}\n\n"

            if run is None or run.status in ("complete", "failed", "aborted", "resumable"):
                yield f"event: done\ndata: {json.dumps({'status': run.status if run else 'unknown'})}\n\n"
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")
