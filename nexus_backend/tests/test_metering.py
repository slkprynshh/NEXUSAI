"""
Focused unit tests for the metering ledger — the part of the system the
blueprint calls "the whole business" (services/metering.py docstring).
Requires the dev Postgres instance (see README). Run with:
    pytest tests/test_metering.py -v
"""

import uuid

import pytest
import pytest_asyncio

from app.database import tenant_session
from app.models.run import Run
from app.models.workspace import Tenant, User
from app.services import metering


async def _make_run(session, tenant_id, user_id, depth: str) -> uuid.UUID:
    """Ledger entries carry a real FK to `runs` — correctly so, since a
    ledger row for a nonexistent run would be a data-integrity bug in
    production. Tests need a real row, not just a random UUID."""
    quote = metering.get_quote(depth)
    run = Run(tenant_id=tenant_id, user_id=user_id, objective="pytest run", depth=depth, quoted_units=quote.units)
    session.add(run)
    await session.flush()
    return run.id


@pytest_asyncio.fixture
async def seeded_user():
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    async with tenant_session(str(tenant_id)) as session:
        session.add(Tenant(id=tenant_id, name="pytest-tenant"))
        session.add(User(id=user_id, tenant_id=tenant_id, email=f"{user_id}@test.local", units_balance=20))
        await session.flush()
    yield tenant_id, user_id


@pytest.mark.asyncio
async def test_hold_then_full_release_refunds_everything(seeded_user):
    """The No-Charge Guarantee: a failed run's hold is released in full."""
    tenant_id, user_id = seeded_user
    quote = metering.get_quote("standard")  # 4 units

    async with tenant_session(str(tenant_id)) as session:
        run_id = await _make_run(session, tenant_id, user_id, "standard")
        held = await metering.place_hold(session, tenant_id=tenant_id, user_id=user_id, run_id=run_id, quote=quote)
        balance_after_hold = await metering.get_balance(session, user_id)
    assert held == pytest.approx(4.8)  # 4 * 1.2 buffer
    assert balance_after_hold == pytest.approx(20 - 4.8)

    async with tenant_session(str(tenant_id)) as session:
        await metering.release_full_hold(
            session, tenant_id=tenant_id, user_id=user_id, run_id=run_id, held_amount=held
        )
        balance_final = await metering.get_balance(session, user_id)
    assert balance_final == pytest.approx(20), "failed run must cost exactly zero"


@pytest.mark.asyncio
async def test_hold_then_capture_charges_only_actual_usage(seeded_user):
    """Completed run: only actual usage is charged, remainder of the hold
    (including the 20% buffer) comes back."""
    tenant_id, user_id = seeded_user
    quote = metering.get_quote("lite")  # 1 unit

    async with tenant_session(str(tenant_id)) as session:
        run_id = await _make_run(session, tenant_id, user_id, "lite")
        held = await metering.place_hold(session, tenant_id=tenant_id, user_id=user_id, run_id=run_id, quote=quote)

    actual_used = 0.6  # less than the 1.2 unit hold
    async with tenant_session(str(tenant_id)) as session:
        await metering.capture_and_release(
            session,
            tenant_id=tenant_id,
            user_id=user_id,
            run_id=run_id,
            held_amount=held,
            actual_used=actual_used,
        )
        balance_final = await metering.get_balance(session, user_id)

    assert balance_final == pytest.approx(20 - actual_used), "must charge exactly actual usage, not the full hold"


@pytest.mark.asyncio
async def test_insufficient_balance_blocks_hold(seeded_user):
    tenant_id, user_id = seeded_user
    quote = metering.get_quote("deep")  # 12 units -> 14.4 hold

    async with tenant_session(str(tenant_id)) as session:
        # drain the user's balance first
        await metering.top_up(session, tenant_id=tenant_id, user_id=user_id, units=-19)  # leaves ~1
        run_id = await _make_run(session, tenant_id, user_id, "deep")

    async with tenant_session(str(tenant_id)) as session:
        with pytest.raises(metering.InsufficientUnitsError):
            await metering.place_hold(session, tenant_id=tenant_id, user_id=user_id, run_id=run_id, quote=quote)


@pytest.mark.asyncio
async def test_ledger_is_append_only_and_sums_correctly(seeded_user):
    """Sanity check on the core trust claim: SUM(ledger entries) for a user
    always equals their balance — the ledger is the source of truth, not a
    cached number that can drift."""
    from sqlalchemy import select

    from app.models.ledger import LedgerEntry

    tenant_id, user_id = seeded_user
    quote = metering.get_quote("standard")

    async with tenant_session(str(tenant_id)) as session:
        run_id = await _make_run(session, tenant_id, user_id, "standard")
        held = await metering.place_hold(session, tenant_id=tenant_id, user_id=user_id, run_id=run_id, quote=quote)
    async with tenant_session(str(tenant_id)) as session:
        await metering.capture_and_release(
            session, tenant_id=tenant_id, user_id=user_id, run_id=run_id, held_amount=held, actual_used=2.0
        )

    async with tenant_session(str(tenant_id)) as session:
        result = await session.execute(select(LedgerEntry.amount).where(LedgerEntry.user_id == user_id))
        entries = [float(a) for a in result.scalars().all()]
        balance = await metering.get_balance(session, user_id)

    assert sum(entries) == pytest.approx(balance - 20), "ledger sum must reconcile exactly with balance movement"

