import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, status
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select

from ..auth import IdentityDep, create_access_token
from ..database import WorkerSessionLocal
from ..models.workspace import Tenant, User, Workspace
from ..schemas.api import UserOut

router = APIRouter(prefix="/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class SignupRequest(BaseModel):
    email: str = Field(pattern=r"^[^@]+@[^@]+\.[^@]+$")
    password: str = Field(min_length=6)
    tenant_name: Optional[str] = "Default Workspace"


class LoginRequest(BaseModel):
    email: str = Field(pattern=r"^[^@]+@[^@]+\.[^@]+$")
    password: str


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


@router.post("/signup", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest):
    async with WorkerSessionLocal() as session:
        async with session.begin():
            # Check existing email
            result = await session.execute(select(User).where(User.email == body.email))
            existing = result.scalar_one_or_none()
            if existing:
                raise HTTPException(status_code=400, detail="User with this email already exists")

            tenant = Tenant(name=body.tenant_name or "Default Workspace")
            session.add(tenant)
            await session.flush()

            hashed_pw = pwd_context.hash(body.password)
            user = User(
                tenant_id=tenant.id,
                email=body.email,
                password_hash=hashed_pw,
                plan="pro",
                units_balance=100.0,
            )
            session.add(user)
            await session.flush()

            # Create default workspace for user
            ws = Workspace(
                tenant_id=tenant.id,
                owner_id=user.id,
                name=f"{body.tenant_name or 'Default'} Workspace"
            )
            session.add(ws)
            await session.commit()

            token = create_access_token(tenant_id=tenant.id, user_id=user.id, email=user.email)
            return AuthTokenResponse(
                access_token=token,
                token_type="bearer",
                user=UserOut.model_validate(user)
            )


@router.post("/login", response_model=AuthTokenResponse)
async def login(body: LoginRequest):
    async with WorkerSessionLocal() as session:
        result = await session.execute(select(User).where(User.email == body.email))
        user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if user.password_hash:
        if not pwd_context.verify(body.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password")
    else:
        # Dev user fallback if no password hash set yet
        pass

    token = create_access_token(tenant_id=user.tenant_id, user_id=user.id, email=user.email)
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserOut.model_validate(user)
    )


@router.get("/me", response_model=UserOut)
async def get_me(identity: IdentityDep):
    async with WorkerSessionLocal() as session:
        result = await session.execute(select(User).where(User.id == identity.user_id))
        user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserOut.model_validate(user)
