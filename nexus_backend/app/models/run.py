import uuid
from datetime import datetime

from sqlalchemy import Integer, Numeric, String, DateTime, JSON, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, GUID

JSON_TYPE = JSONB().with_variant(JSON(), "sqlite")


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    objective: Mapped[str] = mapped_column(String, nullable=False)
    depth: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, default="queued")
    quoted_units: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    hold_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    used_units: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    max_steps: Mapped[int] = mapped_column(Integer, default=20)
    max_seconds: Mapped[int] = mapped_column(Integer, default=900)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String, nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RunStep(Base):
    __tablename__ = "run_steps"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    run_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    agent: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str] = mapped_column(String, nullable=False)
    model_tier: Mapped[str | None] = mapped_column(String, nullable=True)
    model_name: Mapped[str | None] = mapped_column(String, nullable=True)
    tool_calls: Mapped[list] = mapped_column(JSON_TYPE, default=list)
    input_summary: Mapped[str | None] = mapped_column(String, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(String, nullable=True)
    source_ids_touched: Mapped[list] = mapped_column(JSON_TYPE, default=list)
    output_payload: Mapped[dict] = mapped_column(JSON_TYPE, default=dict)
    tokens_in: Mapped[int] = mapped_column(Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, default=0)
    cost_units: Mapped[float] = mapped_column(Numeric(12, 4), default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="complete")
    warning: Mapped[str | None] = mapped_column(String, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
