"""
Entitlement & Metering service (blueprint Part 4.4, 5.1).

This is the whole business, per the blueprint's own framing: "Without it
there is no product, and the #1 industry complaint lives here." The
implementation follows the pseudocode in blueprint 4.4 almost line for line:

    quote = estimate(objective, depth, workspace_size)
    if user.units_available < quote: block, offer top-up
    hold = place_hold(user, quote * 1.2)   # reserve, don't capture
    ...
    on terminal state:
        complete -> capture actual units used, release the remainder
        failed/aborted -> release the entire hold

Every movement is one INSERT into the append-only ledger_entries table.
Nothing here ever UPDATEs a balance in place — `users.units_balance` is a
denormalized cache, kept in sync in the same transaction as each ledger
insert, but the ledger is the source of truth and the thing you'd show a
customer who disputes a charge (blueprint 4.4, "the ledger as append-only,
double-entry... When a customer disputes a charge, you can show them the
exact ledger.").
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.ledger import LedgerEntry
from ..models.workspace import User

# Run depth pricing — mirrors frontend/nexus_frontend/data/mock.py RUN_DEPTHS
# and blueprint Part 5.1's published price table exactly. In production this
# would be a `plan_depths` table so pricing can change without a deploy, but
# keeping it a constant here makes the number impossible to drift silently
# between frontend and backend during early development.
RUN_DEPTHS = {
    "lite": {"units": 1, "cost_usd": 0.03, "eta": "~1 min", "label": "Lite"},
    "standard": {"units": 4, "cost_usd": 0.35, "eta": "~3-5 min", "label": "Standard"},
    "deep": {"units": 12, "cost_usd": 1.09, "eta": "~10-15 min", "label": "Deep"},
}

# A run can never exceed its quote by more than this without pausing to ask
# (blueprint Part 5.1, rule #2; Part 4.4 admission control).
HOLD_BUFFER_MULTIPLIER = 1.20


class InsufficientUnitsError(Exception):
    pass


class BudgetExceededError(Exception):
    """Raised when a run's actual cost would exceed its hold by more than
    the buffer. The run engine catches this and pauses the run rather than
    silently overspending — see services/run_engine.py `_check_admission`."""


@dataclass
class Quote:
    depth: str
    units: float
    cost_usd: float


def get_quote(depth: str) -> Quote:
    if depth not in RUN_DEPTHS:
        raise ValueError(f"Unknown run depth: {depth}")
    info = RUN_DEPTHS[depth]
    return Quote(depth=depth, units=info["units"], cost_usd=info["cost_usd"])


async def get_balance(session: AsyncSession, user_id: uuid.UUID) -> float:
    result = await session.execute(select(User.units_balance).where(User.id == user_id))
    row = result.scalar_one_or_none()
    return float(row) if row is not None else 0.0


async def _write_ledger_entry(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    run_id: uuid.UUID | None,
    entry_type: str,
    amount: float,
    reason: str,
) -> LedgerEntry:
    """The one and only place a ledger row is ever written. Also updates the
    denormalized balance cache on `users` in the same transaction, so a
    balance check never has to SUM the whole ledger on the hot path."""
    entry = LedgerEntry(
        tenant_id=tenant_id,
        user_id=user_id,
        run_id=run_id,
        entry_type=entry_type,
        amount=amount,
        reason=reason,
    )
    session.add(entry)
    await session.execute(
        update(User).where(User.id == user_id).values(units_balance=User.units_balance + amount)
    )
    await session.flush()
    return entry


async def place_hold(
    session: AsyncSession, *, tenant_id: uuid.UUID, user_id: uuid.UUID, run_id: uuid.UUID, quote: Quote
) -> float:
    """
    Reserve units for a run before it starts. Returns the amount held
    (quote * buffer). Raises InsufficientUnitsError if the user's balance
    can't cover it — the API layer turns this into "block, offer top-up"
    (blueprint 4.4) rather than letting a run start underfunded.
    """
    hold_amount = round(quote.units * HOLD_BUFFER_MULTIPLIER, 4)
    balance = await get_balance(session, user_id)
    if balance < hold_amount:
        raise InsufficientUnitsError(
            f"Balance {balance} insufficient for hold of {hold_amount} units"
        )
    await _write_ledger_entry(
        session,
        tenant_id=tenant_id,
        user_id=user_id,
        run_id=run_id,
        entry_type="hold",
        amount=-hold_amount,
        reason=f"Hold placed for run {run_id} ({quote.depth}, {quote.units}u quoted + 20% buffer)",
    )
    return hold_amount


async def capture_and_release(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    run_id: uuid.UUID,
    held_amount: float,
    actual_used: float,
) -> None:
    """
    Terminal state: complete. Capture exactly what was used; release the
    remainder of the hold back to the user. This pair of entries is what
    makes the No-Charge Guarantee auditable — sum them and you get exactly
    `-actual_used`, never more.
    """
    # The hold already debited `held_amount`. We now credit back
    # (held_amount - actual_used), i.e. release the unused portion.
    refund = round(held_amount - actual_used, 4)
    if refund > 0:
        await _write_ledger_entry(
            session,
            tenant_id=tenant_id,
            user_id=user_id,
            run_id=run_id,
            entry_type="release",
            amount=refund,
            reason=f"Run {run_id} complete — released unused portion of hold",
        )
    # No separate "capture" entry needed: the original hold entry already
    # represents the debit. We record a zero-amount capture marker purely
    # for ledger legibility/audit trail (blueprint 4.4: "every unit
    # movement is a row with reason, run ID, and balance-after").
    await _write_ledger_entry(
        session,
        tenant_id=tenant_id,
        user_id=user_id,
        run_id=run_id,
        entry_type="capture",
        amount=0,
        reason=f"Run {run_id} verified-complete — captured {actual_used}u",
    )


async def release_full_hold(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    run_id: uuid.UUID,
    held_amount: float,
    reason_suffix: str = "run failed",
) -> None:
    """
    Terminal state: failed / aborted. This is the No-Charge Guarantee
    (blueprint Part 3, row 2) enforced in code, not policy: the entire hold
    is released, unconditionally.
    """
    await _write_ledger_entry(
        session,
        tenant_id=tenant_id,
        user_id=user_id,
        run_id=run_id,
        entry_type="release",
        amount=held_amount,
        reason=f"Run {run_id} — {reason_suffix} — full hold refunded, no charge",
    )


async def get_total_held(session: AsyncSession, run_id: uuid.UUID) -> float:
    """Sum of all 'hold' ledger entries for a run (each stored as a negative
    debit). A run can accumulate more than one hold if it was paused and
    extended (extend_hold below) — resume logic needs the true total, not
    just the original quote's hold, or admission control would wrongly
    think a resumed run has less budget than it was actually granted."""
    result = await session.execute(
        select(LedgerEntry.amount).where(LedgerEntry.run_id == run_id, LedgerEntry.entry_type == "hold")
    )
    return -sum(float(a) for a in result.scalars().all())


async def extend_hold(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    run_id: uuid.UUID,
    additional_units: float,
) -> float:
    """
    Approve additional budget for a run that paused at its admission-control
    ceiling (blueprint Part 11's human-in-the-loop pattern, applied to
    budget rather than a risky action: "I've prepared this action. Do you
    want me to continue?"). This is a second 'hold' ledger entry against the
    same run_id — the append-only design means the full history of exactly
    what was approved, and when, is preserved rather than overwritten.
    """
    balance = await get_balance(session, user_id)
    if balance < additional_units:
        raise InsufficientUnitsError(
            f"Balance {balance} insufficient for extension of {additional_units} units"
        )
    await _write_ledger_entry(
        session,
        tenant_id=tenant_id,
        user_id=user_id,
        run_id=run_id,
        entry_type="hold",
        amount=-additional_units,
        reason=f"User-approved extension for run {run_id}: +{additional_units}u",
    )
    return additional_units


async def top_up(
    session: AsyncSession, *, tenant_id: uuid.UUID, user_id: uuid.UUID, units: float
) -> None:
    """One-time top-ups never expire and never alter the recurring plan
    (blueprint 5.2) — this function has no interaction with subscription
    renewal logic by design."""
    await _write_ledger_entry(
        session,
        tenant_id=tenant_id,
        user_id=user_id,
        run_id=None,
        entry_type="topup",
        amount=units,
        reason=f"Top-up purchase: +{units}u",
    )
