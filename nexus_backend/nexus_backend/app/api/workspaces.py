import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from ..auth import Identity, get_current_identity
from ..database import tenant_session
from ..models.claim import Claim
from ..models.run import Run
from ..models.workspace import VerifiedFact, Workspace
from ..schemas.api import DisagreementOut, RunDepthOut, RunDisagreementOut, WorkspaceCreate, WorkspaceOut
from ..services.metering import RUN_DEPTHS

router = APIRouter()


@router.get("/plans/depths", response_model=list[RunDepthOut], tags=["plans"])
async def list_run_depths():
    return [
        RunDepthOut(key=key, label=info["label"], units=info["units"], cost_usd=info["cost_usd"], eta=info["eta"],
                    description=_DESCRIPTIONS[key])
        for key, info in RUN_DEPTHS.items()
    ]


_DESCRIPTIONS = {
    "lite": "A quick sourced answer. 2-4 sources, no full verification pass.",
    "standard": "Structured report, 8-15 sources, full claim verification, exports.",
    "deep": "Full dossier, 25-40 sources, cross-source conflict analysis.",
}


@router.get("/workspaces", response_model=list[WorkspaceOut], tags=["workspaces"])
async def list_workspaces(identity: Identity = Depends(get_current_identity)):
    async with tenant_session(str(identity.tenant_id)) as session:
        result = await session.execute(
            select(Workspace).where(Workspace.owner_id == identity.user_id)
        )
        workspaces = result.scalars().all()

        out = []
        for ws in workspaces:
            fact_count = await session.scalar(
                select(func.count(VerifiedFact.id)).where(VerifiedFact.workspace_id == ws.id)
            )
            out.append(WorkspaceOut(id=ws.id, name=ws.name, facts=fact_count or 0, sources=0))
        return out


@router.post("/workspaces", response_model=WorkspaceOut, tags=["workspaces"])
async def create_workspace(body: WorkspaceCreate, identity: Identity = Depends(get_current_identity)):
    async with tenant_session(str(identity.tenant_id)) as session:
        ws = Workspace(tenant_id=identity.tenant_id, owner_id=identity.user_id, name=body.name)
        session.add(ws)
        await session.flush()
        await session.refresh(ws)
        return WorkspaceOut(id=ws.id, name=ws.name, facts=0, sources=0)


@router.get("/workspaces/{workspace_id}/disagreement", response_model=DisagreementOut, tags=["workspaces"])
async def get_disagreement(
    workspace_id: uuid.UUID, recent_limit: int = 10, identity: Identity = Depends(get_current_identity)
):
    """
    Disagreement Rate: the fraction of all claims ever investigated in this
    Workspace that landed `conflicting`. Unlike Perplexity's Model Council
    (which shows model disagreement for a single query), this is an
    accumulated signal across a Workspace's whole history — a rising rate on
    a due-diligence Workspace means "this subject's public claims are
    getting less consistent over time," which requires persistent Workspace
    history to compute and can't be replicated by a stateless per-query tool.

    Costs nothing new to compute — it's an aggregate over claim states the
    Verifier already writes on every run (see services/agents.py
    run_verifier).
    """
    async with tenant_session(str(identity.tenant_id)) as session:
        # Overall totals across every run ever attached to this workspace.
        totals_result = await session.execute(
            select(
                func.count(Claim.id),
                func.count(Claim.id).filter(Claim.state == "conflicting"),
            )
            .select_from(Claim)
            .join(Run, Run.id == Claim.run_id)
            .where(Run.workspace_id == workspace_id)
        )
        total_claims, conflicting_claims = totals_result.one()
        total_claims = total_claims or 0
        conflicting_claims = conflicting_claims or 0
        overall_rate = round(conflicting_claims / total_claims, 4) if total_claims else 0.0

        # Per-run breakdown for a trend view (most recent first).
        runs_result = await session.execute(
            select(Run).where(Run.workspace_id == workspace_id).order_by(Run.created_at.desc()).limit(recent_limit)
        )
        runs = runs_result.scalars().all()

        recent_runs: list[RunDisagreementOut] = []
        for run in runs:
            run_totals = await session.execute(
                select(
                    func.count(Claim.id),
                    func.count(Claim.id).filter(Claim.state == "conflicting"),
                ).where(Claim.run_id == run.id)
            )
            run_total, run_conflicting = run_totals.one()
            run_total = run_total or 0
            run_conflicting = run_conflicting or 0
            recent_runs.append(
                RunDisagreementOut(
                    run_id=run.id,
                    objective=run.objective,
                    total_claims=run_total,
                    conflicting_claims=run_conflicting,
                    rate=round(run_conflicting / run_total, 4) if run_total else 0.0,
                    created_at=run.created_at,
                )
            )

        return DisagreementOut(
            workspace_id=workspace_id,
            total_claims=total_claims,
            conflicting_claims=conflicting_claims,
            rate=overall_rate,
            recent_runs=recent_runs,
        )
