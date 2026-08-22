import datetime
from typing import Dict, List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from ..auth import IdentityDep

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])

SAAS_PLANS = [
    {
        "id": "basic",
        "name": "Basic",
        "monthly_units": 30,
        "price_usd": 19,
        "annual_price_usd": 15,
        "features": ["30 Work Units / mo", "Standard AI Workers", "Basic RAG Ingestion", "Human Approval", "Standard Support"],
        "is_custom": False
    },
    {
        "id": "pro",
        "name": "Pro Workforce",
        "monthly_units": 300,
        "price_usd": 79,
        "annual_price_usd": 65,
        "features": ["300 Work Units / mo", "All 4 AI Worker Roles", "Verified & Audited Outputs", "Disagreement Analytics", "Developer API Access", "Priority Support"],
        "is_custom": False,
        "is_popular": True
    },
    {
        "id": "enterprise",
        "name": "Enterprise Grid",
        "monthly_units": 2000,
        "price_usd": 499,
        "annual_price_usd": 399,
        "features": ["2,000+ Custom Units", "Dedicated VPC BYOC", "MicroVM Sandboxing", "MCP Gateway", "SAML/OIDC SSO", "SIEM Audit Logging", "Dedicated SLA"],
        "is_custom": True
    }
]

# In-memory store for white-label settings per tenant
TENANT_WHITE_LABEL: Dict[str, dict] = {}
SALES_INQUIRIES: List[dict] = []


class UpgradePlanRequest(BaseModel):
    plan_id: str


class WhiteLabelConfig(BaseModel):
    custom_logo_url: Optional[str] = None
    brand_color: Optional[str] = "#3b82f6"
    company_name: Optional[str] = "NEXUS AI Partner"
    custom_domain: Optional[str] = None


class ContactSalesRequest(BaseModel):
    name: str
    work_email: str
    company_name: str
    team_size: Optional[str] = "10-50"
    use_case: Optional[str] = "Enterprise AI Workforce"


@router.get("/plans")
async def list_plans():
    return SAAS_PLANS


@router.post("/upgrade")
async def upgrade_plan(body: UpgradePlanRequest, identity: IdentityDep = IdentityDep):
    plan = next((p for p in SAAS_PLANS if p["id"] == body.plan_id.lower()), None)
    if not plan:
        raise HTTPException(status_code=400, detail=f"Plan '{body.plan_id}' is invalid")

    return {
        "status": "upgraded",
        "tenant_id": str(identity.tenant_id),
        "new_plan": plan["name"],
        "units_credited": plan["monthly_units"]
    }


@router.post("/contact-sales", status_code=status.HTTP_201_CREATED)
async def contact_sales(body: ContactSalesRequest):
    inquiry = {
        "id": str(uuid.uuid4()),
        "name": body.name,
        "work_email": body.work_email,
        "company_name": body.company_name,
        "team_size": body.team_size,
        "use_case": body.use_case,
        "created_at": datetime.datetime.utcnow().isoformat()
    }
    SALES_INQUIRIES.append(inquiry)
    return {
        "status": "received",
        "message": f"Thank you, {body.name}. An enterprise solutions architect from NEXUS AI will contact {body.work_email} within 4 business hours.",
        "inquiry_id": inquiry["id"]
    }


@router.get("/white-label", response_model=WhiteLabelConfig)
async def get_white_label(identity: IdentityDep = IdentityDep):
    tenant_str = str(identity.tenant_id)
    return TENANT_WHITE_LABEL.get(tenant_str, WhiteLabelConfig())


@router.post("/white-label", response_model=WhiteLabelConfig)
async def save_white_label(body: WhiteLabelConfig, identity: IdentityDep = IdentityDep):
    tenant_str = str(identity.tenant_id)
    TENANT_WHITE_LABEL[tenant_str] = body.model_dump()
    return body
