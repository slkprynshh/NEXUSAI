"""
Typed models for state. Reflex's compiler needs concrete field types (not a
bare `dict`) to resolve nested rx.foreach loops and attribute access in the
frontend bundle. These mirror the entities described in blueprint Part 4.2
(run_step rows) and Part 2.2 (claim verification states) almost exactly —
this is close to the real Pydantic schema the FastAPI backend will use.
"""

import pydantic


class Source(pydantic.BaseModel):
    name: str
    span: str


class Claim(pydantic.BaseModel):
    id: str
    text: str
    state: str  # "verified" | "single_source" | "conflicting" | "unverified"
    sources: list[Source] = []
    note: str = ""


class RunDepth(pydantic.BaseModel):
    key: str
    label: str
    units: int
    cost_usd: float
    eta: str
    description: str


class Workspace(pydantic.BaseModel):
    id: str
    name: str
    facts: int
    sources: int


class DisagreementInfo(pydantic.BaseModel):
    """Mirrors backend DisagreementOut (app/schemas/api.py). A Workspace-
    level signal with no single-query equivalent — see backend
    api/workspaces.py get_disagreement for the full reasoning."""
    total_claims: int
    conflicting_claims: int
    rate: float  # 0.0-1.0


class ExecutionStep(pydantic.BaseModel):
    id: int
    title: str
    agent: str
    detail: str
    status: str
    duration: str
    warning: str = ""
    retry_of: str = ""  # if this step is a retried attempt, names the original step


class RunMeta(pydantic.BaseModel):
    objective: str
    depth: str
    workspace: str
    units_held: float
    units_used: float
    total_time: str
    status: str
    pause_reason: str = ""  # populated when status == "resumable"


class ReceiptRow(pydantic.BaseModel):
    step: int
    agent: str
    model: str
    tool: str
    tokens: str
    cost_units: float
    latency: str


class ReceiptTotals(pydantic.BaseModel):
    quoted_units: int
    used_units: int
    held_units: int
    refunded_units: int
    cost_usd: float
    total_time: str
    receipt_id: str


class ReportSummary(pydantic.BaseModel):
    total: int
    verified: int
    single_source: int
    conflicting: int
    unverified: int
