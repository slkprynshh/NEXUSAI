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

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select

from .database import SessionLocal
from .models.workspace import User


class Identity:
    def __init__(self, tenant_id: uuid.UUID, user_id: uuid.UUID):
        self.tenant_id = tenant_id
        self.user_id = user_id


async def get_current_identity(authorization: str = Header(...)) -> Identity:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Expected 'Bearer <user_id>' header")
    raw = authorization.removeprefix("Bearer ").strip()
    try:
        user_id = uuid.UUID(raw)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid bearer token")

    # Auth lookups run without a tenant context set yet (that's the point —
    # we're establishing it), so this uses SessionLocal directly. RLS still
    # applies since `nexus_app` has no BYPASSRLS grant; with no
    # app.current_tenant set, current_setting(...) returns NULL and RLS
    # denies all rows — so this specific lookup-by-id-only pattern would
    # actually return nothing under RLS. We therefore look the user up via
    # the worker role's bypass for this one auth-resolution query, exactly
    # like the job-queue dispatcher does, and nowhere else.
    from .database import WorkerSessionLocal

    async with WorkerSessionLocal() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="Unknown user")
    return Identity(tenant_id=user.tenant_id, user_id=user.id)


IdentityDep = Depends(get_current_identity)
