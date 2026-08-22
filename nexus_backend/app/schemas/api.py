"""
API response/request schemas. Deliberately shaped to match
nexus_frontend/nexus_frontend/models.py field-for-field, so the frontend's
`# BACKEND:` seams (state.py) are close to a drop-in swap once wired up.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Workspaces
# ---------------------------------------------------------------------------
class WorkspaceOut(BaseModel):
    id: uuid.UUID
    name: str
    facts: int
    sources: int

    model_config = {"from_attributes": True}


class WorkspaceCreate(BaseModel):
    name: str


# ---------------------------------------------------------------------------
# Run depths / quote
# ---------------------------------------------------------------------------
class RunDepthOut(BaseModel):
    key: str
    label: str
    units: float
    cost_usd: float
    eta: str
    description: str


class QuoteOut(BaseModel):
    depth: str
    units: float
    cost_usd: float
    balance_after: float
    exceeds_balance: bool


# ---------------------------------------------------------------------------
# Disagreement Rate — a Workspace-level signal with no single-query
# equivalent (contrast with Perplexity's Model Council, which surfaces
# disagreement per-query but doesn't accumulate it). What fraction of
# claims investigated in this Workspace, across its whole history, have
# landed `conflicting`? A rising rate on a due-diligence Workspace is a
# genuinely differentiated, low-cost-to-compute signal — it's just an
# aggregate over data the Verifier already writes.
# ---------------------------------------------------------------------------
class RunDisagreementOut(BaseModel):
    run_id: uuid.UUID
    objective: str
    total_claims: int
    conflicting_claims: int
    rate: float
    created_at: datetime


class DisagreementOut(BaseModel):
    workspace_id: uuid.UUID
    total_claims: int
    conflicting_claims: int
    rate: float
    recent_runs: list[RunDisagreementOut]


# ---------------------------------------------------------------------------
# Runs
# ---------------------------------------------------------------------------
class RunCreate(BaseModel):
    objective: str = Field(min_length=3)
    depth: str = Field(pattern="^(lite|standard|deep)$")
    workspace_id: uuid.UUID | None = None
    max_steps: int | None = Field(default=None, ge=1, le=50)
    max_seconds: int | None = Field(default=None, ge=10, le=3600)


class RunOut(BaseModel):
    id: uuid.UUID
    objective: str
    depth: str
    status: str
    quoted_units: float
    used_units: float
    workspace_id: uuid.UUID | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    error: str | None

    model_config = {"from_attributes": True}


class RunStepOut(BaseModel):
    id: uuid.UUID
    step_index: int
    agent: str
    title: str
    model_tier: str | None
    model_name: str | None
    tool_calls: list
    output_summary: str | None
    tokens_in: int
    tokens_out: int
    cost_units: float
    latency_ms: int
    status: str
    warning: str | None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Report / Proof Layer
# ---------------------------------------------------------------------------
class SourceOut(BaseModel):
    name: str
    span: str

    model_config = {"from_attributes": True}


class ClaimOut(BaseModel):
    id: uuid.UUID
    text: str
    state: str
    note: str | None
    sources: list[SourceOut]

    model_config = {"from_attributes": True}


class ReportSummaryOut(BaseModel):
    total: int
    verified: int
    single_source: int
    conflicting: int
    unverified: int


class ReportOut(BaseModel):
    run_id: uuid.UUID
    title: str
    summary: ReportSummaryOut
    claims: list[ClaimOut]


# ---------------------------------------------------------------------------
# Receipt / ledger
# ---------------------------------------------------------------------------
class ReceiptRowOut(BaseModel):
    step: int
    agent: str
    model: str | None
    tool: str
    tokens: str
    cost_units: float
    latency: str


class ReceiptTotalsOut(BaseModel):
    quoted_units: float
    used_units: float
    held_units: float
    refunded_units: float
    cost_usd: float
    total_time: str
    receipt_id: str


class ReceiptOut(BaseModel):
    totals: ReceiptTotalsOut
    rows: list[ReceiptRowOut]


# ---------------------------------------------------------------------------
# User / entitlement
# ---------------------------------------------------------------------------
class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    plan: str
    units_balance: float

    model_config = {"from_attributes": True}


class TopUpRequest(BaseModel):
    units: float = Field(gt=0, le=5000)


# ---------------------------------------------------------------------------
# Resume / extend — blueprint Part 11 human-in-the-loop, applied to budget
# ---------------------------------------------------------------------------
class ExtendRequest(BaseModel):
    additional_units: float = Field(gt=0, le=1000)

