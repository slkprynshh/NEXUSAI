"""
Demo authentication.

For local dev / this deliverable, auth is a deliberately simple bearer
scheme: `Authorization: Bearer <user_id>`, where <user_id> must exist in the
`users` table. This is NOT how you'd do production auth — swap this module
for Clerk or Supabase Auth (blueprint 4.7 tech stack table) and have
`get_current_identity` verify their JWT instead. Everything downstream
(every API route) depends only on getting back a (tenant_id, user_id) pair,
so that swap touches exactly this one file.
"""

import uuid
from datetime import datetime, timedelta
from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException
from jose import JWTError, jwt
from sqlalchemy import select

from .config import settings
from .database import SessionLocal, WorkerSessionLocal
from .models.workspace import User


class Identity:
    def __init__(self, tenant_id: uuid.UUID, user_id: uuid.UUID, email: Optional[str] = None):
        self.tenant_id = tenant_id
        self.user_id = user_id
        self.email = email


def create_access_token(tenant_id: uuid.UUID, user_id: uuid.UUID, email: str, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = {
        "tenant_id": str(tenant_id),
        "user_id": str(user_id),
        "sub": email,
        "exp": datetime.utcnow() + (expires_delta or timedelta(days=7))
    }
    return jwt.encode(to_encode, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def get_current_identity(authorization: str = Header(...)) -> Identity:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Expected 'Bearer <token>' header")
    raw = authorization.removeprefix("Bearer ").strip()

    # 1. Try decoding as JWT token first
    try:
        payload = jwt.decode(raw, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        tenant_id_str = payload.get("tenant_id")
        user_id_str = payload.get("user_id")
        email = payload.get("sub")
        if tenant_id_str and user_id_str:
            return Identity(
                tenant_id=uuid.UUID(tenant_id_str),
                user_id=uuid.UUID(user_id_str),
                email=email
            )
    except JWTError:
        pass

    # 2. Fall back to UUID bearer token for local dev compatibility
    try:
        user_id = uuid.UUID(raw)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid bearer or JWT token")

    async with WorkerSessionLocal() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(status_code=401, detail="Unknown user")
    return Identity(tenant_id=user.tenant_id, user_id=user.id, email=user.email)


IdentityDep = Annotated[Identity, Depends(get_current_identity)]
