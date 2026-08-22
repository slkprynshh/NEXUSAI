import uuid
from datetime import datetime

from sqlalchemy import DateTime, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, GUID


class LedgerEntry(Base):
    """
    Append-only. Never UPDATE or DELETE a row here — the metering.py service
    enforces this by only ever exposing an `insert` operation. Balance is
    always SUM(amount) for a user, computed on read, never cached in a
    mutable column on this table (the `users.units_balance` column is a
    denormalized cache updated in the same transaction as the insert, purely
    for fast balance checks — this table is the source of truth).
    """

    __tablename__ = "ledger_entries"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    run_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    entry_type: Mapped[str] = mapped_column(String, nullable=False)  # hold|capture|release|topup|grant
    amount: Mapped[float] = mapped_column(Numeric(12, 4), nullable=False)
    reason: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
