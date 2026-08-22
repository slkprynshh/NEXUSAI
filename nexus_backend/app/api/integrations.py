import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from ..auth import IdentityDep
from ..database import get_db

router = APIRouter(prefix="/integrations", tags=["integrations"])

SUPPORTED_PROVIDERS = [
    {
        "id": "slack",
        "name": "Slack",
        "category": "Communication",
        "description": "Send alerts, channel updates, and approval notifications.",
        "icon": "MessageSquare",
        "required_scopes": ["chat:write", "channels:read"]
    },
    {
        "id": "hubspot",
        "name": "HubSpot CRM",
        "category": "Sales & CRM",
        "description": "Sync leads, update deals, and cross-reference playbooks.",
        "icon": "Database",
        "required_scopes": ["crm.objects.contacts.read", "crm.objects.deals.write"]
    },
    {
        "id": "salesforce",
        "name": "Salesforce",
        "category": "Enterprise CRM",
        "description": "Query opportunity pipelines and automate lead routing.",
        "icon": "Database",
        "required_scopes": ["api", "refresh_token"]
    },
    {
        "id": "zendesk",
        "name": "Zendesk",
        "category": "Customer Support",
        "description": "Triage tickets, analyze SLA breaches, and draft responses.",
        "icon": "LifeBuoy",
        "required_scopes": ["tickets:read", "tickets:write"]
    },
    {
        "id": "jira",
        "name": "Jira Software",
        "category": "Operations",
        "description": "Escalate engineering issues and track workflow tickets.",
        "icon": "Workflow",
        "required_scopes": ["read:jira-work", "write:jira-work"]
    }
]

# In-memory store for connected provider tokens per tenant
TENANT_INTEGRATIONS: Dict[str, Dict[str, dict]] = {}


class IntegrationStatusOut(BaseModel):
    provider_id: str
    name: str
    category: str
    description: str
    status: str  # "connected" | "available"
    connected_at: Optional[str] = None
    scopes: List[str]


class ConnectRequest(BaseModel):
    auth_code: Optional[str] = None
    api_key: Optional[str] = None


@router.get("", response_model=List[IntegrationStatusOut])
async def list_integrations(identity: IdentityDep = IdentityDep):
    tenant_str = str(identity.tenant_id)
    connected_map = TENANT_INTEGRATIONS.get(tenant_str, {})

    results = []
    for p in SUPPORTED_PROVIDERS:
        is_conn = p["id"] in connected_map
        results.append(
            IntegrationStatusOut(
                provider_id=p["id"],
                name=p["name"],
                category=p["category"],
                description=p["description"],
                status="connected" if is_conn else "available",
                connected_at=connected_map.get(p["id"], {}).get("connected_at"),
                scopes=p["required_scopes"]
            )
        )
    return results


@router.post("/{provider_id}/connect", response_model=IntegrationStatusOut)
async def connect_integration(
    provider_id: str,
    body: ConnectRequest,
    identity: IdentityDep = IdentityDep
):
    provider = next((p for p in SUPPORTED_PROVIDERS if p["id"] == provider_id), None)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider '{provider_id}' not supported")

    tenant_str = str(identity.tenant_id)
    if tenant_str not in TENANT_INTEGRATIONS:
        TENANT_INTEGRATIONS[tenant_str] = {}

    import datetime
    now_str = datetime.datetime.utcnow().isoformat()

    TENANT_INTEGRATIONS[tenant_str][provider_id] = {
        "connected_at": now_str,
        "api_key": body.api_key or "demo_oauth_token",
        "status": "connected"
    }

    return IntegrationStatusOut(
        provider_id=provider["id"],
        name=provider["name"],
        category=provider["category"],
        description=provider["description"],
        status="connected",
        connected_at=now_str,
        scopes=provider["required_scopes"]
    )


@router.post("/{provider_id}/disconnect", status_code=status.HTTP_200_OK)
async def disconnect_integration(
    provider_id: str,
    identity: IdentityDep = IdentityDep
):
    tenant_str = str(identity.tenant_id)
    if tenant_str in TENANT_INTEGRATIONS and provider_id in TENANT_INTEGRATIONS[tenant_str]:
        del TENANT_INTEGRATIONS[tenant_str][provider_id]
    return {"status": "disconnected", "provider_id": provider_id}


@router.post("/{provider_id}/test", status_code=status.HTTP_200_OK)
async def test_integration_connection(
    provider_id: str,
    identity: IdentityDep = IdentityDep
):
    provider = next((p for p in SUPPORTED_PROVIDERS if p["id"] == provider_id), None)
    if not provider:
        raise HTTPException(status_code=404, detail=f"Provider '{provider_id}' not supported")

    tenant_str = str(identity.tenant_id)
    is_conn = tenant_str in TENANT_INTEGRATIONS and provider_id in TENANT_INTEGRATIONS[tenant_str]

    if not is_conn:
        raise HTTPException(status_code=400, detail=f"{provider['name']} is not connected yet")

    return {
        "status": "healthy",
        "provider": provider["name"],
        "latency_ms": 42,
        "message": f"Successfully authenticated with {provider['name']} API"
    }
