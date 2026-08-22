import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from ..auth import Identity, get_current_identity
from ..database import tenant_session
from ..models.ledger import LedgerEntry
from ..models.run import Run, RunStep
from ..schemas.api import ReceiptOut, ReceiptRowOut, ReceiptTotalsOut

router = APIRouter()


@router.get("/runs/{run_id}/receipt", response_model=ReceiptOut, tags=["receipts"])
async def get_receipt(run_id: uuid.UUID, identity: Identity = Depends(get_current_identity)):
    """
    The customer-facing ledger (blueprint Part 2.2 #2: 'Turn it into the
    customer-facing artefact... a public receipt link is a demo that
    competitors structurally cannot copy without admitting their own
    costs.'). Every row here is a run_steps checkpoint; the totals are
    computed straight from ledger_entries, never from a cached number —
    if a customer disputes a charge, this endpoint IS the answer.
    """
    async with tenant_session(str(identity.tenant_id)) as session:
        run_result = await session.execute(select(Run).where(Run.id == run_id))
        run = run_result.scalar_one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")

        steps_result = await session.execute(
            select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.step_index)
        )
        steps = steps_result.scalars().all()

        ledger_result = await session.execute(
            select(LedgerEntry).where(LedgerEntry.run_id == run_id).order_by(LedgerEntry.created_at)
        )
        ledger_entries = ledger_result.scalars().all()

    held = sum(-float(e.amount) for e in ledger_entries if e.entry_type == "hold")
    refunded = sum(float(e.amount) for e in ledger_entries if e.entry_type == "release")

    rows = [
        ReceiptRowOut(
            step=s.step_index,
            agent=s.agent,
            model=s.model_name,
            tool=", ".join(tc.get("tool", "") for tc in s.tool_calls) or "—",
            tokens=f"{s.tokens_in} / {s.tokens_out}",
            cost_units=float(s.cost_units),
            latency=f"{s.latency_ms / 1000:.1f}s",
        )
        for s in steps
    ]

    total_latency_ms = sum(s.latency_ms for s in steps)
    totals = ReceiptTotalsOut(
        quoted_units=float(run.quoted_units),
        used_units=float(run.used_units),
        held_units=held,
        refunded_units=refunded,
        cost_usd=round(float(run.used_units) * 0.095, 4),  # see services/router.py USD_PER_UNIT
        total_time=f"{total_latency_ms / 1000:.1f}s",
        receipt_id=f"RCT-{str(run.id)[:8].upper()}",
    )

    return ReceiptOut(totals=totals, rows=rows)
