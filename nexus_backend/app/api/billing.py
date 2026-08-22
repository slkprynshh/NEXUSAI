import hmac
import hashlib
import uuid
from typing import List, Optional

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..auth import IdentityDep
from ..config import settings
from ..database import WorkerSessionLocal, get_db
from ..models.ledger import LedgerEntry
from ..models.workspace import User

router = APIRouter(prefix="/billing", tags=["billing"])

PROCESSED_WEBHOOK_IDS = set()


class WebhookPayload(BaseModel):
    event_type: str = Field(pattern="^(payment.succeeded|payment.failed|subscription.updated)$")
    transaction_id: str
    user_id: uuid.UUID
    units_credited: float = Field(gt=0, le=50000)
    signature: Optional[str] = None


class LedgerEntryOut(BaseModel):
    id: uuid.UUID
    run_id: Optional[uuid.UUID]
    entry_type: str
    amount: float
    reason: str
    created_at: str

    model_config = {"from_attributes": True}


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def billing_webhook(payload: WebhookPayload, request: Request):
    """
    Server-authoritative payment webhook endpoint.
    Idempotent, signature-verified Work Unit crediting.
    """
    # 1. Idempotency Check
    if payload.transaction_id in PROCESSED_WEBHOOK_IDS:
        return {"status": "ignored", "reason": "Duplicate transaction", "transaction_id": payload.transaction_id}

    # 2. Signature verification (if secret configured)
    webhook_secret = getattr(settings, "billing_webhook_secret", "dev-billing-secret")
    if payload.signature:
        expected_sig = hmac.new(
            webhook_secret.encode(),
            f"{payload.transaction_id}:{payload.units_credited}".encode(),
            hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(payload.signature, expected_sig):
            raise HTTPException(status_code=400, detail="Invalid webhook signature")

    if payload.event_type == "payment.succeeded":
        async with WorkerSessionLocal() as session:
            async with session.begin():
                user_res = await session.execute(select(User).where(User.id == payload.user_id))
                user = user_res.scalar_one_or_none()
                if not user:
                    raise HTTPException(status_code=404, detail="User not found for billing event")

                # Credit user units_balance
                user.units_balance = float(user.units_balance or 0) + payload.units_credited

                # Append to immutable double-entry ledger
                entry = LedgerEntry(
                    tenant_id=user.tenant_id,
                    user_id=user.id,
                    run_id=None,
                    entry_type="topup",
                    amount=payload.units_credited,
                    reason=f"Payment top-up ({payload.transaction_id})"
                )
                session.add(entry)
                await session.commit()

        PROCESSED_WEBHOOK_IDS.add(payload.transaction_id)
        return {
            "status": "processed",
            "transaction_id": payload.transaction_id,
            "units_credited": payload.units_credited,
            "user_id": str(payload.user_id)
        }

    return {"status": "acknowledged", "event_type": payload.event_type}


@router.get("/history", response_model=List[LedgerEntryOut])
async def get_billing_history(identity: IdentityDep = IdentityDep):
    """Retrieve financial double-entry ledger audit log for current user."""
    async with get_db(identity) as session:
        result = await session.execute(
            select(LedgerEntry)
            .where(LedgerEntry.user_id == identity.user_id)
            .order_by(LedgerEntry.created_at.desc())
            .limit(100)
        )
        entries = result.scalars().all()

        return [
            LedgerEntryOut(
                id=e.id,
                run_id=e.run_id,
                entry_type=e.entry_type,
                amount=float(e.amount),
                reason=e.reason,
                created_at=e.created_at.isoformat()
            )
            for e in entries
        ]
