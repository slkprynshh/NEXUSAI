from fastapi import APIRouter, Depends
from sqlalchemy import select

from ..auth import Identity, get_current_identity
from ..database import tenant_session
from ..models.workspace import User
from ..schemas.api import TopUpRequest, UserOut
from ..services import metering

router = APIRouter()


@router.get("/users/me", response_model=UserOut, tags=["users"])
async def get_me(identity: Identity = Depends(get_current_identity)):
    async with tenant_session(str(identity.tenant_id)) as session:
        result = await session.execute(select(User).where(User.id == identity.user_id))
        return result.scalar_one()


@router.post("/users/me/topup", response_model=UserOut, tags=["users"])
async def top_up(body: TopUpRequest, identity: Identity = Depends(get_current_identity)):
    """One-time top-ups, never expire, never alter the recurring plan
    (blueprint 5.2 — also an Apple 3.1.1 requirement for IAP-purchased
    currency)."""
    async with tenant_session(str(identity.tenant_id)) as session:
        await metering.top_up(session, tenant_id=identity.tenant_id, user_id=identity.user_id, units=body.units)
        result = await session.execute(select(User).where(User.id == identity.user_id))
        return result.scalar_one()
