import datetime
import secrets
import uuid
from typing import Dict, List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from ..auth import IdentityDep

router = APIRouter(prefix="/developer/keys", tags=["developer_keys"])

# In-memory API key store per tenant
TENANT_API_KEYS: Dict[str, List[dict]] = {}


class CreateKeyRequest(BaseModel):
    name: str
    rate_limit_per_min: Optional[int] = 60


class ApiKeyOut(BaseModel):
    id: str
    name: str
    key_prefix: str
    raw_key: Optional[str] = None
    rate_limit_per_min: int
    created_at: str
    last_used_at: Optional[str] = None
    total_calls: int


@router.get("", response_model=List[ApiKeyOut])
async def list_api_keys(identity: IdentityDep = IdentityDep):
    tenant_str = str(identity.tenant_id)
    keys = TENANT_API_KEYS.get(tenant_str, [])
    return [
        ApiKeyOut(
            id=k["id"],
            name=k["name"],
            key_prefix=k["key_prefix"],
            rate_limit_per_min=k["rate_limit_per_min"],
            created_at=k["created_at"],
            last_used_at=k["last_used_at"],
            total_calls=k["total_calls"]
        )
        for k in keys
    ]


@router.post("", response_model=ApiKeyOut, status_code=status.HTTP_201_CREATED)
async def create_api_key(body: CreateKeyRequest, identity: IdentityDep = IdentityDep):
    tenant_str = str(identity.tenant_id)
    if tenant_str not in TENANT_API_KEYS:
        TENANT_API_KEYS[tenant_str] = []

    key_id = str(uuid.uuid4())
    secret_part = secrets.token_hex(16)
    full_key = f"nx_live_{secret_part}"
    prefix = f"nx_live_{secret_part[:4]}..."
    now_str = datetime.datetime.utcnow().isoformat()

    key_record = {
        "id": key_id,
        "name": body.name or "Default API Key",
        "full_key": full_key,
        "key_prefix": prefix,
        "rate_limit_per_min": body.rate_limit_per_min or 60,
        "created_at": now_str,
        "last_used_at": None,
        "total_calls": 0
    }

    TENANT_API_KEYS[tenant_str].append(key_record)

    return ApiKeyOut(
        id=key_record["id"],
        name=key_record["name"],
        key_prefix=key_record["key_prefix"],
        raw_key=full_key,
        rate_limit_per_min=key_record["rate_limit_per_min"],
        created_at=key_record["created_at"],
        last_used_at=None,
        total_calls=0
    )


@router.delete("/{key_id}", status_code=status.HTTP_200_OK)
async def revoke_api_key(key_id: str, identity: IdentityDep = IdentityDep):
    tenant_str = str(identity.tenant_id)
    if tenant_str in TENANT_API_KEYS:
        TENANT_API_KEYS[tenant_str] = [k for k in TENANT_API_KEYS[tenant_str] if k["id"] != key_id]
    return {"status": "revoked", "key_id": key_id}
