import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from ..auth import Identity, get_current_identity
from ..database import tenant_session
from ..models.claim import Claim, ClaimSource
from ..models.run import Run
from ..schemas.api import ClaimOut, ReportOut, ReportSummaryOut, SourceOut

router = APIRouter()


@router.get("/runs/{run_id}/report", response_model=ReportOut, tags=["reports"])
async def get_report(run_id: uuid.UUID, identity: Identity = Depends(get_current_identity)):
    async with tenant_session(str(identity.tenant_id)) as session:
        run_result = await session.execute(select(Run).where(Run.id == run_id))
        run = run_result.scalar_one_or_none()
        if run is None:
            raise HTTPException(status_code=404, detail="Run not found")

        claims_result = await session.execute(
            select(Claim).where(Claim.run_id == run_id).order_by(Claim.ordinal)
        )
        claims = claims_result.scalars().all()

        claim_outs = []
        counts = {"verified": 0, "single_source": 0, "conflicting": 0, "unverified": 0}
        for claim in claims:
            counts[claim.state] = counts.get(claim.state, 0) + 1
            sources_result = await session.execute(
                select(ClaimSource).where(ClaimSource.claim_id == claim.id)
            )
            sources = sources_result.scalars().all()
            claim_outs.append(
                ClaimOut(
                    id=claim.id,
                    text=claim.text,
                    state=claim.state,
                    note=claim.note,
                    sources=[SourceOut(name=s.source_name, span=s.span_text) for s in sources],
                )
            )

        summary = ReportSummaryOut(total=len(claims), **counts)
        return ReportOut(
            run_id=run.id,
            title=f"Investigation report — {run.objective[:60]}",
            summary=summary,
            claims=claim_outs,
        )
